
import { useEffect, useRef, useState } from "react";
import {
  Cloud, Folder, FolderPlus, File, FileText, Image, Video, Music,
  RefreshCw, Download, HardDrive, Upload, CheckCircle2, X, Trash2,
  RotateCcw, Recycle, Clock, ChevronRight, Home, MoreVertical,
  Pencil, Move, AlertCircle,
} from "lucide-react";

import {
  getFiles,
  getTrashFiles,
  scanStorage,
  uploadFile,
  moveToTrash,
  restoreFile,
  permanentlyDeleteFile,
  emptyTrash,
  getFolders,
  getFolderContents,
  createFolder,
  renameFolder,
  moveFolder,
  moveFolderToTrash,
  getTrashFolders,
  restoreFolder,
  permanentlyDeleteFolder,
  renameFile,
  moveFile,
} from "./api";

function formatSize(bytes = 0) {
  if (!bytes) return "0 Bytes";
  const units = ["Bytes", "KB", "MB", "GB", "TB"];
  const index = Math.floor(Math.log(bytes) / Math.log(1024));
  return `${(bytes / Math.pow(1024, index)).toFixed(2)} ${units[index]}`;
}

function formatDate(date) {
  return date ? new Date(date).toLocaleDateString() : "";
}

function getFileIcon(mimeType) {
  if (mimeType?.startsWith("image/")) return Image;
  if (mimeType?.startsWith("video/")) return Video;
  if (mimeType?.startsWith("audio/")) return Music;
  if (mimeType === "application/pdf") return FileText;
  return File;
}

export default function App() {
  const [files, setFiles] = useState([]);
  const [folders, setFolders] = useState([]);
  const [trashFiles, setTrashFiles] = useState([]);
  const [trashFolders, setTrashFolders] = useState([]);

  const [activeTab, setActiveTab] = useState("files");
  const [currentFolder, setCurrentFolder] = useState(null);
  const [breadcrumbs, setBreadcrumbs] = useState([]);

  const [loading, setLoading] = useState(true);
  const [trashLoading, setTrashLoading] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadQueue, setUploadQueue] = useState([]);

  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [dragging, setDragging] = useState(false);

  const fileInputRef = useRef(null);

  function clearNotices() {
    setError("");
    setMessage("");
  }

  async function loadCurrentFolder(folderId = currentFolder?.id ?? null) {
    setLoading(true);
    clearNotices();

    try {
      if (folderId === null) {
        const [folderData, fileData] = await Promise.all([
          getFolders(null),
          getFiles(null),
        ]);
        setFolders(folderData.folders || []);
        setFiles(fileData.files || []);
      } else {
        const data = await getFolderContents(folderId);
        setFolders(data.folders || []);
        setFiles(data.files || []);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadTrash() {
    setTrashLoading(true);
    try {
      const [fileData, folderData] = await Promise.all([
        getTrashFiles(),
        getTrashFolders(),
      ]);
      setTrashFiles(fileData.files || []);
      setTrashFolders(folderData.folders || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setTrashLoading(false);
    }
  }

  async function refreshAll() {
    await Promise.all([loadCurrentFolder(), loadTrash()]);
  }

  function openFolder(folder) {
    setCurrentFolder(folder);
    setBreadcrumbs((previous) => [...previous, folder]);
    loadCurrentFolder(folder.id);
  }

  function navigateToBreadcrumb(index) {
    if (index === -1) {
      setCurrentFolder(null);
      setBreadcrumbs([]);
      loadCurrentFolder(null);
      return;
    }

    const nextBreadcrumbs = breadcrumbs.slice(0, index + 1);
    const folder = nextBreadcrumbs[nextBreadcrumbs.length - 1];

    setBreadcrumbs(nextBreadcrumbs);
    setCurrentFolder(folder);
    loadCurrentFolder(folder.id);
  }

  async function handleCreateFolder() {
    const name = window.prompt("Enter a name for the new folder:");
    if (!name?.trim()) return;

    try {
      setProcessing(true);
      clearNotices();
      await createFolder(name.trim(), currentFolder?.id ?? null);
      setMessage(`Folder "${name.trim()}" created.`);
      await loadCurrentFolder();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  async function handleRenameFolder(folder) {
    const name = window.prompt("Enter the new folder name:", folder.name);
    if (!name?.trim() || name.trim() === folder.name) return;

    try {
      setProcessing(true);
      clearNotices();
      await renameFolder(folder.id, name.trim());
      setMessage("Folder renamed successfully.");
      await loadCurrentFolder();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  async function handleMoveFolder(folder) {
    const value = window.prompt(
      "Enter destination folder ID. Leave blank to move to the root folder:"
    );
    if (value === null) return;

    const parentId = value.trim() === "" ? null : Number(value);
    if (parentId !== null && (!Number.isInteger(parentId) || parentId <= 0)) {
      setError("Enter a valid folder ID.");
      return;
    }

    try {
      setProcessing(true);
      clearNotices();
      await moveFolder(folder.id, parentId);
      setMessage(`Folder "${folder.name}" moved.`);
      await loadCurrentFolder();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  async function handleFolderTrash(folder) {
    if (!window.confirm(
      `Move "${folder.name}" and its contents to the Recycle Bin?`
    )) return;

    try {
      setProcessing(true);
      clearNotices();
      await moveFolderToTrash(folder.id);
      setMessage(`Folder "${folder.name}" moved to Recycle Bin.`);
      await loadCurrentFolder();
      await loadTrash();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  async function handleRenameFile(file) {
    const name = window.prompt("Enter the new file name:", file.name);
    if (!name?.trim() || name.trim() === file.name) return;

    try {
      setProcessing(true);
      clearNotices();
      await renameFile(file.id, name.trim());
      setMessage("File renamed successfully.");
      await loadCurrentFolder();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  async function handleMoveFile(file) {
    const value = window.prompt(
      "Enter destination folder ID. Leave blank to move to the root folder:"
    );
    if (value === null) return;

    const folderId = value.trim() === "" ? null : Number(value);
    if (folderId !== null && (!Number.isInteger(folderId) || folderId <= 0)) {
      setError("Enter a valid folder ID.");
      return;
    }

    try {
      setProcessing(true);
      clearNotices();
      await moveFile(file.id, folderId);
      setMessage(`File "${file.name}" moved.`);
      await loadCurrentFolder();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  async function handleMoveToTrash(file) {
    try {
      setProcessing(true);
      clearNotices();
      await moveToTrash(file.id);
      setMessage(`"${file.name}" moved to Recycle Bin.`);
      await loadCurrentFolder();
      await loadTrash();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  async function handlePermanentDeleteFile(file) {
    if (!window.confirm(`Permanently delete "${file.name}"? This cannot be undone.`)) return;

    try {
      setProcessing(true);
      clearNotices();
      await permanentlyDeleteFile(file.id);
      setMessage(`"${file.name}" permanently deleted.`);
      await loadCurrentFolder();
      await loadTrash();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  async function handleRestoreFile(file) {
    try {
      setProcessing(true);
      clearNotices();
      await restoreFile(file.id);
      setMessage(`"${file.name}" restored.`);
      await loadCurrentFolder();
      await loadTrash();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  async function handleRestoreFolder(folder) {
    try {
      setProcessing(true);
      clearNotices();
      await restoreFolder(folder.id);
      setMessage(`Folder "${folder.name}" restored.`);
      await loadCurrentFolder();
      await loadTrash();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  async function handlePermanentDeleteFolder(folder) {
    if (!window.confirm(
      `Permanently delete "${folder.name}" and its deleted contents? This cannot be undone.`
    )) return;

    try {
      setProcessing(true);
      clearNotices();
      await permanentlyDeleteFolder(folder.id);
      setMessage(`Folder "${folder.name}" permanently deleted.`);
      await loadCurrentFolder();
      await loadTrash();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  async function handleUpload(selectedFiles) {
    if (!selectedFiles?.length) return;

    setUploading(true);
    setActiveTab("files");
    clearNotices();

    const queue = Array.from(selectedFiles).map((file) => ({
      name: file.name,
      progress: 0,
      status: "waiting",
    }));

    setUploadQueue(queue);

    let uploadedCount = 0;
    const failures = [];

    for (let i = 0; i < selectedFiles.length; i++) {
      const file = selectedFiles[i];

      setUploadQueue((previous) =>
        previous.map((item, index) =>
          index === i ? { ...item, status: "uploading" } : item
        )
      );

      try {
        await uploadFile(
          file,
          (progress) => {
            setUploadQueue((previous) =>
              previous.map((item, index) =>
                index === i ? { ...item, progress } : item
              )
            );
          },
          currentFolder?.id ?? null
        );

        uploadedCount++;
        setUploadQueue((previous) =>
          previous.map((item, index) =>
            index === i
              ? { ...item, progress: 100, status: "completed" }
              : item
          )
        );
      } catch (err) {
        failures.push(`${file.name}: ${err.message}`);
        setUploadQueue((previous) =>
          previous.map((item, index) =>
            index === i
              ? { ...item, status: "failed", error: err.message }
              : item
          )
        );
      }
    }

    await loadCurrentFolder();

    if (failures.length) {
      setError(`${uploadedCount} uploaded. Failed: ${failures.join("; ")}`);
    } else {
      setMessage(`${uploadedCount} file(s) uploaded successfully.`);
    }

    setUploading(false);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  async function refreshStorage() {
    try {
      setScanning(true);
      clearNotices();
      const result = await scanStorage();
      await loadCurrentFolder();
      setMessage(`Scan completed. ${result.discovered} new file(s) discovered.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setScanning(false);
    }
  }

  async function handleEmptyTrash() {
    const total = trashFiles.length + trashFolders.length;
    if (!total) return;

    if (!window.confirm(
      `Permanently delete all ${total} item(s) in the Recycle Bin? This cannot be undone.`
    )) return;

    setError("");
    setMessage("The current API empties deleted files only. Folder items must be deleted individually.");
    try {
      setProcessing(true);
      await emptyTrash();
      await loadTrash();
      setMessage("Deleted files permanently removed. Folder items remain in the Recycle Bin.");
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  }

  function handleFileSelection(event) {
    handleUpload(event.target.files);
  }

  function handleDragOver(event) {
    event.preventDefault();
    if (!uploading) setDragging(true);
  }

  function handleDragLeave(event) {
    event.preventDefault();
    setDragging(false);
  }

  function handleDrop(event) {
    event.preventDefault();
    setDragging(false);
    if (!uploading) handleUpload(event.dataTransfer.files);
  }

  useEffect(() => {
    refreshAll();
    // Initial load only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const totalSize = files.reduce((total, file) => total + (file.size || 0), 0);
  const completedUploads = uploadQueue.filter(
    (item) => item.status === "completed"
  ).length;

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-6 py-5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="bg-blue-600 p-2 rounded-xl text-white">
              <Cloud size={25} />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900">PiCloud</h1>
              <p className="text-xs text-slate-500">Your personal cloud storage</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <input
              ref={fileInputRef}
              type="file"
              multiple
              className="hidden"
              onChange={handleFileSelection}
            />
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading || scanning || activeTab !== "files"}
              className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white px-4 py-2 rounded-lg text-sm"
            >
              <Upload size={16} /> Upload files
            </button>
            <button
              onClick={refreshStorage}
              disabled={scanning || uploading}
              className="flex items-center gap-2 bg-slate-700 hover:bg-slate-800 disabled:opacity-50 text-white px-4 py-2 rounded-lg text-sm"
            >
              <RefreshCw size={16} className={scanning ? "animate-spin" : ""} />
              {scanning ? "Scanning..." : "Refresh storage"}
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-6 py-10">
        <div className="mb-7">
          <h2 className="text-2xl font-bold text-slate-900">
            {activeTab === "files" ? "My Files" : "Recycle Bin"}
          </h2>
          <p className="text-slate-500 mt-1">
            {activeTab === "files"
              ? "Manage your files and folders."
              : "Deleted items are kept here for 30 days."}
          </p>
        </div>

        {error && (
          <div className="mb-5 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            <AlertCircle size={18} className="shrink-0 mt-0.5" />
            <span>{error}</span>
            <button onClick={() => setError("")} className="ml-auto"><X size={16} /></button>
          </div>
        )}

        {message && (
          <div className="mb-5 flex items-start gap-2 rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-700">
            <CheckCircle2 size={18} className="shrink-0 mt-0.5" />
            <span>{message}</span>
            <button onClick={() => setMessage("")} className="ml-auto"><X size={16} /></button>
          </div>
        )}

        <div className="flex items-center gap-2 border-b border-slate-200 mb-7">
          <button
            onClick={() => {
              setActiveTab("files");
              clearNotices();
              loadCurrentFolder();
            }}
            className={`flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 ${
              activeTab === "files"
                ? "border-blue-600 text-blue-600"
                : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
          >
            <HardDrive size={17} /> My Files
          </button>
          <button
            onClick={() => {
              setActiveTab("trash");
              clearNotices();
              loadTrash();
            }}
            className={`flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 ${
              activeTab === "trash"
                ? "border-blue-600 text-blue-600"
                : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
          >
            <Recycle size={17} /> Recycle Bin
            <span className="text-xs bg-slate-100 px-2 py-0.5 rounded-full">
              {trashFiles.length + trashFolders.length}
            </span>
          </button>
        </div>

        {activeTab === "files" ? (
          <>
            <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
              <nav className="flex items-center flex-wrap gap-1 text-sm text-slate-500">
                <button
                  onClick={() => navigateToBreadcrumb(-1)}
                  className="flex items-center gap-1 hover:text-blue-600"
                >
                  <Home size={16} /> My Files
                </button>
                {breadcrumbs.map((folder, index) => (
                  <span key={folder.id} className="flex items-center gap-1">
                    <ChevronRight size={15} />
                    <button
                      onClick={() => navigateToBreadcrumb(index)}
                      className={`hover:text-blue-600 ${
                        index === breadcrumbs.length - 1
                          ? "font-semibold text-slate-800"
                          : ""
                      }`}
                    >
                      {folder.name}
                    </button>
                  </span>
                ))}
              </nav>

              <button
                onClick={handleCreateFolder}
                disabled={processing || uploading}
                className="flex items-center gap-2 border border-slate-300 bg-white hover:bg-slate-50 px-3 py-2 rounded-lg text-sm disabled:opacity-50"
              >
                <FolderPlus size={16} /> New folder
              </button>
            </div>

            <div
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              className={`bg-white rounded-xl border ${
                dragging ? "border-blue-500 border-2 bg-blue-50" : "border-slate-200"
              } shadow-sm overflow-hidden`}
            >
              {dragging && (
                <div className="bg-blue-50 text-blue-700 text-center py-3 text-sm font-medium">
                  Drop files here to upload to this folder
                </div>
              )}

              <div className="px-5 py-4 border-b border-slate-100 flex flex-wrap justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-slate-800">
                    {currentFolder?.name || "Storage"}
                  </h3>
                  <p className="text-xs text-slate-500 mt-1">
                    {folders.length} folder(s) · {files.length} file(s) · {formatSize(totalSize)}
                  </p>
                </div>
                <button
                  onClick={() => loadCurrentFolder()}
                  disabled={loading}
                  className="text-slate-500 hover:text-blue-600"
                  title="Refresh current folder"
                >
                  <RefreshCw size={17} className={loading ? "animate-spin" : ""} />
                </button>
              </div>

              {loading ? (
                <div className="p-10 text-center text-slate-500">Loading files...</div>
              ) : folders.length === 0 && files.length === 0 ? (
                <div className="p-12 text-center">
                  <Folder size={44} className="mx-auto text-slate-300" />
                  <p className="mt-4 font-medium text-slate-700">This folder is empty</p>
                  <p className="text-sm text-slate-500 mt-1">
                    Create a folder or upload files to get started.
                  </p>
                </div>
              ) : (
                <div className="divide-y divide-slate-100">
                  {folders.map((folder) => (
                    <div
                      key={`folder-${folder.id}`}
                      className="px-5 py-4 flex items-center justify-between gap-4 hover:bg-slate-50"
                    >
                      <button
                        onClick={() => openFolder(folder)}
                        className="flex items-center gap-3 min-w-0 text-left"
                      >
                        <div className="bg-amber-50 text-amber-600 p-3 rounded-lg">
                          <Folder size={22} />
                        </div>
                        <div className="min-w-0">
                          <p className="font-medium text-slate-800 truncate">{folder.name}</p>
                          <p className="text-xs text-slate-500 mt-1">Folder</p>
                        </div>
                      </button>

                      <div className="flex items-center gap-2 shrink-0">
                        <button
                          onClick={() => handleRenameFolder(folder)}
                          disabled={processing}
                          title="Rename folder"
                          className="p-2 text-slate-400 hover:text-blue-600"
                        >
                          <Pencil size={16} />
                        </button>
                        <button
                          onClick={() => handleMoveFolder(folder)}
                          disabled={processing}
                          title="Move folder"
                          className="p-2 text-slate-400 hover:text-blue-600"
                        >
                          <Move size={16} />
                        </button>
                        <button
                          onClick={() => handleFolderTrash(folder)}
                          disabled={processing}
                          title="Move to Recycle Bin"
                          className="p-2 text-slate-400 hover:text-red-600"
                        >
                          <Trash2 size={17} />
                        </button>
                        <button
                          onClick={() => openFolder(folder)}
                          className="p-2 text-slate-400 hover:text-blue-600"
                          title="Open folder"
                        >
                          <ChevronRight size={18} />
                        </button>
                      </div>
                    </div>
                  ))}

                  {files.map((file) => {
                    const Icon = getFileIcon(file.mime_type);
                    return (
                      <div
                        key={`file-${file.id}`}
                        className="px-5 py-4 flex items-center justify-between gap-4 hover:bg-slate-50"
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <div className="bg-slate-100 text-slate-500 p-3 rounded-lg">
                            <Icon size={22} />
                          </div>
                          <div className="min-w-0">
                            <p className="font-medium text-slate-800 truncate">{file.name}</p>
                            <p className="text-xs text-slate-500 mt-1">
                              {formatSize(file.size)} · {formatDate(file.created_at)}
                            </p>
                          </div>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          <a
                            href={`/api/files/${file.id}/download`}
                            className="p-2 text-slate-400 hover:text-blue-600"
                            title="Download"
                          >
                            <Download size={17} />
                          </a>
                          <button
                            onClick={() => handleRenameFile(file)}
                            disabled={processing}
                            title="Rename file"
                            className="p-2 text-slate-400 hover:text-blue-600"
                          >
                            <Pencil size={16} />
                          </button>
                          <button
                            onClick={() => handleMoveFile(file)}
                            disabled={processing}
                            title="Move file"
                            className="p-2 text-slate-400 hover:text-blue-600"
                          >
                            <Move size={16} />
                          </button>
                          <button
                            onClick={() => handleMoveToTrash(file)}
                            disabled={processing}
                            title="Move to Recycle Bin"
                            className="p-2 text-slate-400 hover:text-red-600"
                          >
                            <Trash2 size={17} />
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {uploadQueue.length > 0 && (
              <div className="mt-6 bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
                <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-800">Upload activity</h3>
                    <p className="text-xs text-slate-500 mt-1">
                      {completedUploads} of {uploadQueue.length} completed
                    </p>
                  </div>
                  {!uploading && (
                    <button
                      onClick={() => setUploadQueue([])}
                      className="text-slate-400 hover:text-slate-700"
                      title="Clear upload history"
                    >
                      <X size={18} />
                    </button>
                  )}
                </div>
                <div className="divide-y divide-slate-100">
                  {uploadQueue.map((item, index) => (
                    <div key={`${item.name}-${index}`} className="px-5 py-3">
                      <div className="flex justify-between gap-3 text-sm">
                        <span className="truncate text-slate-700">{item.name}</span>
                        <span className="text-slate-500 shrink-0">
                          {item.status === "completed"
                            ? "Completed"
                            : item.status === "failed"
                              ? "Failed"
                              : `${item.progress}%`}
                        </span>
                      </div>
                      <div className="h-1.5 bg-slate-100 rounded-full mt-2 overflow-hidden">
                        <div
                          className={`h-full rounded-full ${
                            item.status === "failed" ? "bg-red-500" : "bg-blue-600"
                          }`}
                          style={{ width: `${item.progress}%` }}
                        />
                      </div>
                      {item.error && (
                        <p className="text-xs text-red-600 mt-1">{item.error}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        ) : (
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-semibold text-slate-800">Deleted items</h3>
                <p className="text-xs text-slate-500 mt-1">
                  {trashFolders.length} folder(s) · {trashFiles.length} file(s)
                </p>
              </div>
              <button
                onClick={handleEmptyTrash}
                disabled={processing || trashFiles.length === 0}
                className="flex items-center gap-2 bg-red-50 hover:bg-red-100 text-red-600 disabled:opacity-50 px-3 py-2 rounded-lg text-sm"
              >
                <Trash2 size={16} /> Empty deleted files
              </button>
            </div>

            {trashLoading ? (
              <div className="p-10 text-center text-slate-500">Loading Recycle Bin...</div>
            ) : trashFolders.length === 0 && trashFiles.length === 0 ? (
              <div className="p-12 text-center">
                <Recycle size={44} className="mx-auto text-slate-300" />
                <p className="mt-4 font-medium text-slate-700">Recycle Bin is empty</p>
                <p className="text-sm text-slate-500 mt-1">
                  Deleted files and folders will appear here.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-slate-100">
                {trashFolders.map((folder) => (
                  <div
                    key={`trash-folder-${folder.id}`}
                    className="px-5 py-4 flex flex-wrap items-center justify-between gap-4"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="bg-amber-50 text-amber-600 p-3 rounded-lg">
                        <Folder size={22} />
                      </div>
                      <div className="min-w-0">
                        <p className="font-medium text-slate-800 truncate">{folder.name}</p>
                        <p className="text-xs text-slate-500 mt-1">
                          Folder · {folder.folder_count} folder(s), {folder.file_count} file(s)
                          {" · "}Deleted {formatDate(folder.deleted_at)}
                        </p>
                        <div className="flex items-center gap-1 mt-2 text-xs text-amber-600">
                          <Clock size={13} />
                          {folder.days_remaining === 0
                            ? "Scheduled for automatic deletion"
                            : `${folder.days_remaining} day(s) remaining`}
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      <button
                        onClick={() => handleRestoreFolder(folder)}
                        disabled={processing}
                        className="flex items-center gap-2 text-blue-600 hover:text-blue-800 text-sm disabled:opacity-50"
                      >
                        <RotateCcw size={17} /> Restore
                      </button>
                      <button
                        onClick={() => handlePermanentDeleteFolder(folder)}
                        disabled={processing}
                        className="flex items-center gap-2 text-red-500 hover:text-red-700 text-sm disabled:opacity-50"
                      >
                        <Trash2 size={17} /> Permanently Delete
                      </button>
                    </div>
                  </div>
                ))}

                {trashFiles.map((file) => (
                  <div
                    key={`trash-file-${file.id}`}
                    className="px-5 py-4 flex flex-wrap items-center justify-between gap-4"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="bg-slate-100 text-slate-500 p-3 rounded-lg">
                        {(() => {
                          const Icon = getFileIcon(file.mime_type);
                          return <Icon size={22} />;
                        })()}
                      </div>
                      <div className="min-w-0">
                        <p className="font-medium text-slate-800 truncate">{file.name}</p>
                        <p className="text-xs text-slate-500 mt-1">
                          {formatSize(file.size)} · Deleted {formatDate(file.deleted_at)}
                        </p>
                        <div className="flex items-center gap-1 mt-2 text-xs text-amber-600">
                          <Clock size={13} />
                          {file.days_remaining === 0
                            ? "Scheduled for automatic deletion"
                            : `${file.days_remaining} day(s) remaining`}
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      <button
                        onClick={() => handleRestoreFile(file)}
                        disabled={processing}
                        className="flex items-center gap-2 text-blue-600 hover:text-blue-800 text-sm disabled:opacity-50"
                      >
                        <RotateCcw size={17} /> Restore
                      </button>
                      <button
                        onClick={() => handlePermanentDeleteFile(file)}
                        disabled={processing}
                        className="flex items-center gap-2 text-red-500 hover:text-red-700 text-sm disabled:opacity-50"
                      >
                        <Trash2 size={17} /> Permanently Delete
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
