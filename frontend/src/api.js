
const API_BASE = "/api";

async function handleResponse(response, fallbackMessage) {
  let result;

  try {
    result = await response.json();
  } catch {
    throw new Error("Invalid server response");
  }

  if (!response.ok) {
    throw new Error(result.detail || fallbackMessage);
  }

  return result;
}

// -------------------------
// FILE OPERATIONS
// -------------------------

export async function getFiles(folderId = null) {
  const params = new URLSearchParams();

  if (folderId !== null) {
    params.set("folder_id", folderId);
  }

  const query = params.toString();
  const response = await fetch(
    `${API_BASE}/files/${query ? `?${query}` : ""}`
  );

  return handleResponse(response, "Unable to retrieve files");
}

export async function getTrashFiles() {
  const response = await fetch(`${API_BASE}/files/trash`);
  return handleResponse(response, "Unable to retrieve Recycle Bin files");
}

export async function renameFile(fileId, name) {
  const response = await fetch(
    `${API_BASE}/files/${fileId}/rename`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    }
  );

  return handleResponse(response, "Unable to rename file");
}

export async function moveFile(fileId, folderId) {
  const response = await fetch(
    `${API_BASE}/files/${fileId}/move`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ folder_id: folderId }),
    }
  );

  return handleResponse(response, "Unable to move file");
}

export async function moveToTrash(fileId) {
  const response = await fetch(
    `${API_BASE}/files/${fileId}/trash`,
    { method: "POST" }
  );

  return handleResponse(response, "Unable to move file to Recycle Bin");
}

export async function restoreFile(fileId) {
  const response = await fetch(
    `${API_BASE}/files/${fileId}/restore`,
    { method: "POST" }
  );

  return handleResponse(response, "Unable to restore file");
}

export async function permanentlyDeleteFile(fileId) {
  const response = await fetch(
    `${API_BASE}/files/${fileId}/permanent`,
    { method: "DELETE" }
  );

  return handleResponse(response, "Permanent deletion failed");
}

export async function emptyTrash() {
  const response = await fetch(
    `${API_BASE}/files/trash`,
    { method: "DELETE" }
  );

  return handleResponse(response, "Unable to empty Recycle Bin files");
}

// -------------------------
// FILE UPLOAD
// -------------------------

export function uploadFile(file, onProgress, folderId = null) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();

    xhr.open("POST", `${API_BASE}/files/upload`);

    xhr.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(
          Math.round((event.loaded / event.total) * 100)
        );
      }
    });

    xhr.onload = () => {
      let result;

      try {
        result = JSON.parse(xhr.responseText);
      } catch {
        reject(new Error("Invalid server response"));
        return;
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(result);
      } else {
        reject(new Error(result.detail || "File upload failed"));
      }
    };

    xhr.onerror = () => {
      reject(new Error("Network error during upload"));
    };

    xhr.onabort = () => {
      reject(new Error("Upload cancelled"));
    };

    const formData = new FormData();
    formData.append("file", file);

    if (folderId !== null) {
      formData.append("folder_id", String(folderId));
    }

    xhr.send(formData);
  });
}

export async function scanStorage() {
  const response = await fetch(`${API_BASE}/files/scan`, {
    method: "POST",
  });

  return handleResponse(response, "Storage scan failed");
}

// -------------------------
// FOLDER OPERATIONS
// -------------------------

export async function getFolders(parentId = null) {
  const params = new URLSearchParams();

  if (parentId !== null) {
    params.set("parent_id", parentId);
  }

  const query = params.toString();

  const response = await fetch(
    `${API_BASE}/folders/${query ? `?${query}` : ""}`
  );

  return handleResponse(response, "Unable to retrieve folders");
}

export async function getFolderContents(folderId) {
  const response = await fetch(
    `${API_BASE}/folders/${folderId}`
  );

  return handleResponse(response, "Unable to open folder");
}

export async function createFolder(name, parentId = null) {
  const response = await fetch(`${API_BASE}/folders/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name,
      parent_id: parentId,
    }),
  });

  return handleResponse(response, "Unable to create folder");
}

export async function renameFolder(folderId, name) {
  const response = await fetch(
    `${API_BASE}/folders/${folderId}/rename`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    }
  );

  return handleResponse(response, "Unable to rename folder");
}

export async function moveFolder(folderId, parentId) {
  const response = await fetch(
    `${API_BASE}/folders/${folderId}/move`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ parent_id: parentId }),
    }
  );

  return handleResponse(response, "Unable to move folder");
}

// -------------------------
// FOLDER RECYCLE BIN
// -------------------------

export async function moveFolderToTrash(folderId) {
  const response = await fetch(
    `${API_BASE}/folders/${folderId}/trash`,
    { method: "POST" }
  );

  return handleResponse(response, "Unable to delete folder");
}

export async function getTrashFolders() {
  const response = await fetch(`${API_BASE}/folders/trash`);

  return handleResponse(response, "Unable to retrieve deleted folders");
}

export async function restoreFolder(folderId) {
  const response = await fetch(
    `${API_BASE}/folders/${folderId}/restore`,
    { method: "POST" }
  );

  return handleResponse(response, "Unable to restore folder");
}

export async function permanentlyDeleteFolder(folderId) {
  const response = await fetch(
    `${API_BASE}/folders/${folderId}/permanent`,
    { method: "DELETE" }
  );

  return handleResponse(response, "Unable to permanently delete folder");
}
