import { BrainCircuit } from 'lucide-react';

export default function Header() {
  return (
    <header className="border-b border-border/50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex items-center gap-3">
        <div className="p-2 rounded-xl bg-gradient-to-br from-brand-500 to-brand-700 animate-pulse-glow">
          <BrainCircuit className="w-6 h-6 text-white" />
        </div>
        <div>
          <h1 className="text-xl font-bold tracking-tight bg-gradient-to-r from-brand-300 to-brand-500 bg-clip-text text-transparent">
            HireIQ
          </h1>
          <p className="text-xs text-text-muted">AI-Powered Candidate Analyzer</p>
        </div>
      </div>
    </header>
  );
}
