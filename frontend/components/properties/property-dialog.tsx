"use client";

import { useEffect, useRef, type ReactNode } from "react";

export function PropertyDialog({ titleId, className, onClose, children }: {
  titleId: string;
  className: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current!;
    const previousOverflow = document.body.style.overflow;
    dialog.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      dialog.close();
      document.body.style.overflow = previousOverflow;
    };
  }, []);

  return (
    <dialog ref={ref} aria-labelledby={titleId} className={`!m-auto overflow-hidden bg-[#10151b] p-0 text-white backdrop:bg-black/75 ${className}`}
      onCancel={(event) => { event.preventDefault(); onClose(); }}>
      {children}
    </dialog>
  );
}
