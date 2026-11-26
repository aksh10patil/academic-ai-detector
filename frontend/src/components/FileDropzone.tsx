"use client";

import { FileText, Upload, X } from "lucide-react";
import { useRef, useState } from "react";

interface FileDropzoneProps {
  selectedFile: File | null;
  onFileSelect: (file: File | null) => void;
  disabled?: boolean;
}

const ACCEPTED_EXTENSIONS = [".pdf", ".docx", ".txt"];

export function FileDropzone({
  selectedFile,
  onFileSelect,
  disabled = false,
}: FileDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const file = files[0];
    const lower = file.name.toLowerCase();
    if (!ACCEPTED_EXTENSIONS.some((ext) => lower.endsWith(ext))) {
      alert("Please select a .pdf, .docx, or .txt file.");
      return;
    }
    onFileSelect(file);
  };

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setIsDragging(true);
      }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setIsDragging(false);
        if (!disabled) handleFiles(e.dataTransfer.files);
      }}
      onClick={() => !disabled && inputRef.current?.click()}
      className={`relative flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
        isDragging
          ? "border-stone-900 bg-stone-100"
          : "border-stone-300 bg-stone-50/70 hover:border-stone-400 hover:bg-stone-100/60"
      } ${disabled ? "pointer-events-none opacity-60" : ""}`}
    >
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,.docx,.txt"
        className="hidden"
        onChange={(e) => handleFiles(e.target.files)}
        disabled={disabled}
      />

      {selectedFile ? (
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-stone-900 p-2.5 text-white">
            <FileText className="h-5 w-5" />
          </div>
          <div className="text-left">
            <p className="text-sm font-semibold text-stone-900">
              {selectedFile.name}
            </p>
            <p className="text-xs text-stone-500">
              {(selectedFile.size / 1024).toFixed(1)} KB
            </p>
          </div>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onFileSelect(null);
            }}
            className="ml-2 rounded-full p-1 text-stone-500 hover:bg-stone-200 hover:text-stone-900"
            aria-label="Remove selected file"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ) : (
        <>
          <div className="mb-3 rounded-full bg-stone-200/80 p-3 text-stone-700">
            <Upload className="h-6 w-6" />
          </div>
          <p className="text-sm font-medium text-stone-900">
            Drop your manuscript here, or{" "}
            <span className="underline decoration-stone-400 underline-offset-4">
              browse files
            </span>
          </p>
          <p className="mt-1 text-xs text-stone-500">
            Supports <code>.pdf</code>, <code>.docx</code>, and{" "}
            <code>.txt</code> · Processed 100% in memory on localhost
          </p>
        </>
      )}
    </div>
  );
}
