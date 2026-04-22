import { useCallback } from 'react';
import { Upload, FileText, X, Sparkles, Loader2 } from 'lucide-react';

export default function UploadSection({
  files, setFiles, jobDesc, setJobDesc, onAnalyze, loading, progress,
}) {
  const handleDrop = useCallback((e) => {
    e.preventDefault();
    const dropped = Array.from(e.dataTransfer.files).filter(
      (f) => f.type === 'application/pdf'
    );
    setFiles((prev) => [...prev, ...dropped].slice(0, 10));
  }, [setFiles]);

  const handleFileInput = (e) => {
    const selected = Array.from(e.target.files);
    setFiles((prev) => [...prev, ...selected].slice(0, 10));
  };

  const removeFile = (idx) => {
    setFiles((prev) => prev.filter((_, i) => i !== idx));
  };

  const ready = files.length > 0 && jobDesc.trim().length >= 10;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* ── Upload area ── */}
      <div className="glass rounded-2xl p-6 space-y-4">
        <h2 className="text-lg font-semibold text-text-primary flex items-center gap-2">
          <Upload className="w-5 h-5 text-brand-400" />
          Upload Resumes
        </h2>

        <div
          onDrop={handleDrop}
          onDragOver={(e) => e.preventDefault()}
          className="border-2 border-dashed border-border rounded-xl p-8 text-center
                     hover:border-brand-400 hover:bg-surface-hover/30 transition-all duration-300 cursor-pointer"
          onClick={() => document.getElementById('file-input').click()}
        >
          <Upload className="w-10 h-10 mx-auto text-text-muted mb-3" />
          <p className="text-text-secondary text-sm">
            Drag & drop PDF resumes or <span className="text-brand-400 font-medium">browse</span>
          </p>
          <p className="text-text-muted text-xs mt-1">Up to 10 files</p>
          <input
            id="file-input"
            type="file"
            accept=".pdf"
            multiple
            className="hidden"
            onChange={handleFileInput}
          />
        </div>

        {files.length > 0 && (
          <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
            {files.map((f, i) => (
              <div
                key={`${f.name}-${i}`}
                className="flex items-center gap-3 bg-surface-alt rounded-lg px-3 py-2 group"
              >
                <FileText className="w-4 h-4 text-brand-400 shrink-0" />
                <span className="text-sm text-text-secondary truncate flex-1">{f.name}</span>
                <span className="text-xs text-text-muted">
                  {(f.size / 1024).toFixed(0)} KB
                </span>
                <button
                  onClick={(e) => { e.stopPropagation(); removeFile(i); }}
                  className="opacity-0 group-hover:opacity-100 transition-opacity p-1 rounded hover:bg-danger/20"
                >
                  <X className="w-3.5 h-3.5 text-danger" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* ── Job description + action ── */}
      <div className="glass rounded-2xl p-6 flex flex-col space-y-4">
        <h2 className="text-lg font-semibold text-text-primary flex items-center gap-2">
          <FileText className="w-5 h-5 text-brand-400" />
          Job Description
        </h2>

        <textarea
          value={jobDesc}
          onChange={(e) => setJobDesc(e.target.value)}
          rows={7}
          placeholder="Paste the job description here…"
          className="flex-1 w-full rounded-xl border border-border bg-surface-alt text-text-primary
                     placeholder:text-text-muted px-4 py-3 text-sm resize-none
                     focus:outline-none focus:ring-2 focus:ring-brand-500/50 focus:border-brand-500
                     transition-all duration-200"
        />

        <button
          onClick={onAnalyze}
          disabled={!ready || loading}
          className="w-full py-3.5 rounded-xl font-semibold text-sm
                     bg-gradient-to-r from-brand-500 to-brand-600 text-white
                     hover:from-brand-400 hover:to-brand-500
                     disabled:opacity-40 disabled:cursor-not-allowed
                     transition-all duration-300 flex items-center justify-center gap-2
                     shadow-lg shadow-brand-500/20 hover:shadow-brand-500/40"
        >
          {loading ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              {progress || 'Processing…'}
            </>
          ) : (
            <>
              <Sparkles className="w-4 h-4" />
              Analyze Candidates
            </>
          )}
        </button>
      </div>
    </div>
  );
}
