import { useState } from 'react';
import Header from './components/Header';
import UploadSection from './components/UploadSection';
import ResultsDashboard from './components/ResultsDashboard';
import CandidateModal from './components/CandidateModal';
import { extractTextFromPdf } from './utils/pdfExtractor';
import { rankCandidates } from './utils/api';

export default function App() {
  const [files, setFiles] = useState([]);
  const [jobDesc, setJobDesc] = useState('');
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [progress, setProgress] = useState('');
  const [selected, setSelected] = useState(null);

  const handleAnalyze = async () => {
    if (!files.length || !jobDesc.trim()) return;

    setLoading(true);
    setError(null);
    setResults(null);
    setProgress('Extracting text from PDFs…');

    try {
      const candidates = [];
      for (let i = 0; i < files.length; i++) {
        const f = files[i];
        setProgress(`Reading ${f.name} (${i + 1}/${files.length})…`);
        const text = await extractTextFromPdf(f);
        candidates.push({
          id: f.name.replace(/\.pdf$/i, ''),
          resume_text: text,
          job_description: jobDesc,
        });
      }

      setProgress('Analyzing candidates — this may take a moment…');
      const data = await rankCandidates(candidates);
      setResults(data);
      setProgress('');
    } catch (err) {
      setError(err.message || 'Something went wrong');
      setProgress('');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Header />

      <main className="flex-1 max-w-7xl mx-auto w-full px-4 sm:px-6 lg:px-8 py-8 space-y-8">
        <UploadSection
          files={files}
          setFiles={setFiles}
          jobDesc={jobDesc}
          setJobDesc={setJobDesc}
          onAnalyze={handleAnalyze}
          loading={loading}
          progress={progress}
        />

        {error && (
          <div className="rounded-xl border border-danger/30 bg-danger/10 p-4 text-danger text-sm">
            <strong>Error:</strong> {error}
          </div>
        )}

        {results && (
          <ResultsDashboard
            data={results}
            onSelectCandidate={setSelected}
          />
        )}
      </main>

      {selected && (
        <CandidateModal
          candidate={selected}
          onClose={() => setSelected(null)}
        />
      )}
    </div>
  );
}
