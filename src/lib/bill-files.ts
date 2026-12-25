/** The audit service refuses larger files. */
export const MAX_FILE_MB = 10;

const TYPES_BY_EXTENSION: Record<string, string> = {
  pdf: "application/pdf",
  png: "image/png",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  webp: "image/webp",
  heic: "image/heic",
  heif: "image/heif",
};

export const ACCEPTED_TYPES = [...new Set(Object.values(TYPES_BY_EXTENSION))];

function isSupported(file: File) {
  // Some systems give no type. Then the file name decides.
  const type = file.type || TYPES_BY_EXTENSION[file.name.split(".").pop()?.toLowerCase() ?? ""];
  return ACCEPTED_TYPES.includes(type);
}

function isSameFile(a: File, b: File) {
  return a.name === b.name && a.size === b.size && a.lastModified === b.lastModified;
}

/** Adds the selected files to the list, and tells the visitor which files it did not add. */
export function addBillFiles(current: File[], incoming: File[], maxFiles: number) {
  const files = [...current];
  const wrongType: string[] = [];
  const tooLarge: string[] = [];
  const empty: string[] = [];
  let overLimit = false;

  for (const file of incoming) {
    if (files.some((existing) => isSameFile(existing, file))) {
      continue;
    }
    if (!isSupported(file)) {
      wrongType.push(file.name);
    } else if (file.size === 0) {
      empty.push(file.name);
    } else if (file.size > MAX_FILE_MB * 1024 * 1024) {
      tooLarge.push(file.name);
    } else if (files.length >= maxFiles) {
      overLimit = true;
    } else {
      files.push(file);
    }
  }

  const messages: string[] = [];
  if (wrongType.length > 0) {
    messages.push(`Not added: ${wrongType.join(", ")}. Use PDF, PNG, JPG, WebP, or HEIC files.`);
  }
  if (tooLarge.length > 0) {
    messages.push(`Not added: ${tooLarge.join(", ")}. Each file can have ${MAX_FILE_MB} MB at most.`);
  }
  if (empty.length > 0) {
    messages.push(`Not added: ${empty.join(", ")}. The file is empty.`);
  }
  if (overLimit) {
    messages.push(`You can add ${maxFiles} files at most.`);
  }
  return { files, message: messages.join(" ") };
}
