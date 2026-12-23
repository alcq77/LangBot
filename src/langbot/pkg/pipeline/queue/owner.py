"""Single active process for both Kafka lanes of one instance.

Postgres holds a session advisory lock on a dedicated connection; SQLite
uses an OS file lock alongside its local database. Both release on process
death. Never move a steering event to another process's in-memory registry.
"""

from __future__ import annotations

import asyncio
import hashlib
import os

import sqlalchemy as sa

from .kafka import QueueUnavailable


class KafkaQueueOwner:
    def __init__(self, persistence, identity: str):
        self.persistence = persistence
        self.key = int.from_bytes(hashlib.sha256(identity.encode()).digest()[:8], 'big', signed=True)
        self.connection = None
        self.backend_pid = None
        self.lock_file = None
        self._guard = asyncio.Lock()

    async def start(self):
        engine = self.persistence.get_db_engine()
        if engine.dialect.name == 'postgresql':
            self.connection = await engine.connect()
            try:
                result = await self.connection.execute(
                    sa.text('SELECT pg_try_advisory_lock(:key), pg_backend_pid()'), {'key': self.key}
                )
                locked, self.backend_pid = result.one()
                await self.connection.commit()
                if not locked:
                    raise QueueUnavailable('Another process owns this Kafka pipeline instance')
            except BaseException:
                await self.connection.close()
                self.connection = None
                raise
            return
        if engine.dialect.name != 'sqlite' or not engine.url.database or engine.url.database == ':memory:':
            raise QueueUnavailable('Kafka owner requires PostgreSQL or a persistent local SQLite database')
        filename = engine.url.database + '.pipeline-kafka.lock'
        self.lock_file = open(filename, 'a+b')
        try:
            self.lock_file.seek(0, os.SEEK_END)
            if self.lock_file.tell() == 0:
                self.lock_file.write(b'0')
                self.lock_file.flush()
            self.lock_file.seek(0)
            if os.name == 'nt':
                import msvcrt

                msvcrt.locking(self.lock_file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.lock_file.close()
            self.lock_file = None
            raise QueueUnavailable('Another process owns this local Kafka pipeline instance') from exc

    async def check(self):
        async with self._guard:
            if self.lock_file is not None and not self.lock_file.closed:
                return
            if self.connection is None:
                raise QueueUnavailable('Kafka pipeline owner is not held')
            try:
                pid = (await self.connection.execute(sa.text('SELECT pg_backend_pid()'))).scalar_one()
                await self.connection.commit()
            except Exception as exc:
                raise QueueUnavailable('Kafka pipeline owner connection lost') from exc
            if pid != self.backend_pid:
                raise QueueUnavailable('Kafka pipeline owner connection changed')

    async def close(self):
        async with self._guard:
            if self.connection is not None:
                connection, self.connection = self.connection, None
                try:
                    await connection.execute(sa.text('SELECT pg_advisory_unlock(:key)'), {'key': self.key})
                    await connection.commit()
                except Exception:
                    # Do not return a potentially still-locked session to the pool.
                    # A lost database connection must not abort remaining app shutdown.
                    await connection.invalidate()
                finally:
                    await connection.close()
                    self.backend_pid = None
            if self.lock_file is not None:
                self.lock_file.close()
                self.lock_file = None
