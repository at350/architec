"use client";

import { useState } from "react";
import { FileText, X } from "lucide-react";

import { ACCEPTED_TYPES, addBillFiles, MAX_FILE_MB } from "@/lib/bill-files";

interface FileUploadProps {
  files: File[];
  onFilesChange: (files: File[]) => void;
  maxFiles?: number;
}

function formatFileSize(bytes: number) {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  return bytes < 1024 ** 2 ? `${Math.round(bytes / 1024)} KB` : `${(bytes / 1024 ** 2).toFixed(1)} MB`;
}

export function FileUpload({ files, onFilesChange, maxFiles = 12 }: FileUploadProps) {
  const [dragActive, setDragActive] = useState(false);
  const [notice, setNotice] = useState("");

  const addFiles = (incoming: File[]) => {
    const result = addBillFiles(files, incoming, maxFiles);
    setNotice(result.message);
    onFilesChange(result.files);
  };

  const handleDrag = (event: React.DragEvent) => {
    event.preventDefault();
    setDragActive(event.type === "dragenter" || event.type === "dragover");
  };

  return (
    <div>
      <label
        className={[
          "flex cursor-pointer flex-col items-center rounded-lg border-2 border-dashed px-6 py-12 text-center transition-colors",
          "focus-within:outline-2 focus-within:outline-offset-3 focus-within:outline-heat",
          dragActive ? "border-heat bg-heat-soft" : "border-[#87959b] hover:border-ink hover:bg-page",
        ].join(" ")}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={(event) => {
          event.preventDefault();
          setDragActive(false);
          addFiles(Array.from(event.dataTransfer.files));
        }}
      >
        <input
          type="file"
          multiple
          accept={ACCEPTED_TYPES.join(",")}
          onChange={(event) => {
            addFiles(Array.from(event.target.files ?? []));
            // Lets the visitor add a file again after they remove it.
            event.target.value = "";
          }}
          className="sr-only"
        />
        <span className="text-lg font-semibold">Drop your bills here, or choose files</span>
        <span className="mt-1.5 text-body">PDF files or photos, {maxFiles} at most, {MAX_FILE_MB} MB each</span>
      </label>

      <p role="status" className={notice ? "mt-3 text-heat-text" : "sr-only"}>
        {notice}
      </p>

      {files.length > 0 && (
        <div className="mt-7">
          <h3 className="font-semibold">
            {files.length} {files.length === 1 ? "file" : "files"} ready
          </h3>
          <ul className="mt-2 grid gap-x-8 sm:grid-cols-2">
            {files.map((file, index) => (
              <li key={`${file.name}-${file.lastModified}-${index}`} className="flex min-w-0 items-center gap-3 py-1">
                <FileText className="h-4 w-4 shrink-0 text-muted" aria-hidden />
                <span className="min-w-0 flex-1 truncate" title={file.name}>
                  {file.name}
                </span>
                <span className="tabular shrink-0 text-sm text-muted">{formatFileSize(file.size)}</span>
                <button
                  type="button"
                  onClick={() => {
                    setNotice("");
                    onFilesChange(files.filter((_, position) => position !== index));
                  }}
                  aria-label={`Remove ${file.name}`}
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md text-muted hover:bg-page hover:text-ink"
                >
                  <X className="h-4 w-4" aria-hidden />
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
