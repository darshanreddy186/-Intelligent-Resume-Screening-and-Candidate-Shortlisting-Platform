import { useEffect } from 'react';
import { X, Award, ShieldCheck, Target, MessageSquareText } from 'lucide-react';
import {
  RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar,
  ResponsiveContainer,
} from 'recharts';

export default function CandidateModal({ candidate, onClose }) {
  const { rank, id, fit_score, risk_score, final_score, explanation } = candidate;

  // Close on Escape
  useEffect(() => {
    const handler = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [onClose]);

  const radarData = [
    { metric: 'Fit', value: fit_score * 10 },
    { metric: 'Stability', value: (10 - risk_score) * 10 },
    { metric: 'Final', value: final_score * 10 },
    { metric: 'Low Risk', value: Math.max(0, (10 - risk_score)) * 10 },
  ];

  const riskLabel =
    risk_score < 2.0 ? 'Low' : risk_score < 5.0 ? 'Medium' : 'High';
  const riskColor =
    risk_score < 2.0 ? 'text-success' : risk_score < 5.0 ? 'text-warning' : 'text-danger';

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      onClick={onClose}
    >
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" />

      {/* Modal */}
      <div
        onClick={(e) => e.stopPropagation()}
        className="relative w-full max-w-2xl max-h-[90vh] overflow-y-auto
                   rounded-2xl bg-surface-card border border-border shadow-2xl"
      >
        {/* Header */}
        <div className="sticky top-0 z-10 bg-surface-card/95 backdrop-blur-sm border-b border-border px-6 py-4 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-text-primary capitalize">
              {id.replace(/[_-]/g, ' ')}
            </h2>
            <p className="text-xs text-text-muted">Rank #{rank}</p>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg hover:bg-surface-hover transition-colors"
          >
            <X className="w-5 h-5 text-text-muted" />
          </button>
        </div>

        <div className="p-6 space-y-6">
          {/* Score summary cards */}
          <div className="grid grid-cols-3 gap-3">
            <ScoreCard
              icon={<Target className="w-4 h-4 text-brand-400" />}
              label="Fit Score"
              value={fit_score === 0 ? 'N/A' : `${fit_score.toFixed(1)} / 10`}
            />
            <ScoreCard
              icon={<ShieldCheck className={`w-4 h-4 ${riskColor}`} />}
              label={`Risk (${riskLabel})`}
              value={`${risk_score.toFixed(1)} / 10`}
            />
            <ScoreCard
              icon={<Award className="w-4 h-4 text-brand-300" />}
              label="Final Score"
              value={`${final_score.toFixed(1)} / 10`}
              highlight
            />
          </div>

          {/* Radar chart */}
          <div className="glass rounded-xl p-4">
            <h3 className="text-sm font-semibold text-text-secondary mb-3">Performance Profile</h3>
            <ResponsiveContainer width="100%" height={240}>
              <RadarChart data={radarData}>
                <PolarGrid stroke="oklch(0.35 0.03 260 / 0.5)" />
                <PolarAngleAxis
                  dataKey="metric"
                  tick={{ fill: 'oklch(0.70 0.02 260)', fontSize: 12 }}
                />
                <PolarRadiusAxis
                  angle={30}
                  domain={[0, 100]}
                  tick={{ fill: 'oklch(0.55 0.02 260)', fontSize: 10 }}
                />
                <Radar
                  name="Score"
                  dataKey="value"
                  stroke="oklch(0.58 0.22 260)"
                  fill="oklch(0.58 0.22 260 / 0.25)"
                  strokeWidth={2}
                />
              </RadarChart>
            </ResponsiveContainer>
          </div>

          {/* Explanation */}
          <div className="glass rounded-xl p-5 space-y-3">
            <h3 className="text-sm font-semibold text-text-primary flex items-center gap-2">
              <MessageSquareText className="w-4 h-4 text-brand-400" />
              AI Explanation
            </h3>
            <p className="text-sm text-text-secondary leading-relaxed">
              {explanation || 'No explanation available.'}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

function ScoreCard({ icon, label, value, highlight }) {
  return (
    <div className={`rounded-xl px-4 py-3 text-center
      ${highlight
        ? 'bg-gradient-to-br from-brand-500/20 to-brand-700/20 border border-brand-500/30'
        : 'bg-surface-alt border border-border/50'
      }`}
    >
      <div className="flex justify-center mb-1">{icon}</div>
      <p className="text-xs text-text-muted">{label}</p>
      <p className={`text-lg font-bold ${highlight ? 'text-brand-300' : 'text-text-primary'}`}>
        {value}
      </p>
    </div>
  );
}
