import { type ReactNode, useId, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';

const STORAGE_KEY = 'langbot-knowledge-directory-width';
const DEFAULT_WIDTH = 240;
const MIN_WIDTH = 180;
// The desktop directory appears at 768px. Leave at least half for the document.
const MAX_WIDTH = 384;

function clampWidth(width: number) {
  return Math.round(Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, width)));
}

function initialWidth() {
  try {
    const saved = Number(localStorage.getItem(STORAGE_KEY));
    if (Number.isFinite(saved) && saved > 0) return clampWidth(saved);
  } catch {
    // The pane still works when browser storage is disabled.
  }
  return DEFAULT_WIDTH;
}

export default function DocumentDirectoryPane({
  children,
}: {
  children: ReactNode;
}) {
  const { t } = useTranslation();
  const id = useId();
  const [width, setWidth] = useState(initialWidth);
  const [dragging, setDragging] = useState(false);
  const currentWidth = useRef(width);
  const start = useRef({ x: 0, width, direction: 1 });
  const activePointer = useRef<number | null>(null);

  function updateWidth(value: number) {
    const next = clampWidth(value);
    currentWidth.current = next;
    setWidth(next);
  }

  function commitWidth(value: number) {
    updateWidth(value);
    try {
      // Commit the user's completed gesture immediately, before a reload or
      // navigation can discard a deferred React effect.
      localStorage.setItem(STORAGE_KEY, String(currentWidth.current));
    } catch {
      // Retain the current width in memory only.
    }
  }

  function finishDrag(pointerId: number, value = currentWidth.current) {
    if (activePointer.current !== pointerId) return;
    activePointer.current = null;
    commitWidth(value);
    setDragging(false);
  }

  return (
    <div
      className="relative hidden shrink-0 border-e border-border/75 @3xl/reader:block"
      style={{ width }}
    >
      <div id={id} className="h-full">
        {children}
      </div>
      <div
        role="separator"
        tabIndex={0}
        aria-label={t('knowledge.resizeDirectory')}
        title={t('knowledge.resizeDirectory')}
        aria-controls={id}
        aria-orientation="vertical"
        aria-valuemin={MIN_WIDTH}
        aria-valuemax={MAX_WIDTH}
        aria-valuenow={width}
        data-dragging={dragging}
        className="absolute inset-y-0 -end-1.5 z-10 flex w-3 cursor-col-resize touch-none select-none justify-center outline-none after:w-0.5 after:bg-primary after:opacity-0 after:transition-opacity hover:after:opacity-60 focus-visible:after:opacity-100 data-[dragging=true]:after:opacity-100"
        onPointerDown={(event) => {
          if (event.button !== 0 || !event.isPrimary) return;
          event.preventDefault();
          event.currentTarget.setPointerCapture(event.pointerId);
          activePointer.current = event.pointerId;
          start.current = {
            x: event.clientX,
            width: currentWidth.current,
            direction:
              getComputedStyle(event.currentTarget).direction === 'rtl'
                ? -1
                : 1,
          };
          setDragging(true);
        }}
        onPointerMove={(event) => {
          if (
            !event.isPrimary ||
            activePointer.current !== event.pointerId ||
            !event.currentTarget.hasPointerCapture(event.pointerId)
          )
            return;
          const origin = start.current;
          updateWidth(
            origin.width + (event.clientX - origin.x) * origin.direction,
          );
        }}
        onPointerUp={(event) => {
          if (!event.isPrimary) return;
          const origin = start.current;
          finishDrag(
            event.pointerId,
            origin.width + (event.clientX - origin.x) * origin.direction,
          );
        }}
        onLostPointerCapture={(event) => {
          if (event.isPrimary) finishDrag(event.pointerId);
        }}
        onDoubleClick={() => commitWidth(DEFAULT_WIDTH)}
        onKeyDown={(event) => {
          const step =
            getComputedStyle(event.currentTarget).direction === 'rtl'
              ? -16
              : 16;
          if (event.key === 'ArrowLeft')
            commitWidth(currentWidth.current - step);
          else if (event.key === 'ArrowRight')
            commitWidth(currentWidth.current + step);
          else if (event.key === 'Home') commitWidth(MIN_WIDTH);
          else if (event.key === 'End') commitWidth(MAX_WIDTH);
          else return;
          event.preventDefault();
        }}
      />
    </div>
  );
}
