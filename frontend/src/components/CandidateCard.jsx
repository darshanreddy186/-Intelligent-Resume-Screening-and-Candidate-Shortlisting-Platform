import { Award, ShieldCheck, Target, ChevronRight } from 'lucide-react';

export default function CandidateCard({ candidate, onClick }) {
  const { rank, id, fit_score, risk_score, final_score } = candidate;

  const riskColor =
    risk_score < 2.0 ? 'text-success' :
    risk_score < 5.0 ? 'text-warning' : 'text-danger';

  const riskBg =
    risk_score < 2.0 ? 'bg-success/15' :
    risk_score < 5.0 ? 'bg-warning/15' : 'bg-danger/15';

  const rankBadge =
    rank === 1 ? 'from-yellow-400 to-amber-600' :
    rank === 2 ? 'from-slate-300 to-slate-500' :
    rank === 3 ? 'from-amber-600 to-amber-800' :
    'from-brand-500 to-brand-700';

  return (
    <div
      onClick={onClick}
      className="glass rounded-2xl p-5 cursor-pointer group
                 hover:border-brand-400/40 hover:bg-surface-hover/40
                 transition-all duration-300 hover:-translate-y-0.5
                 hover:shadow-xl hover:shadow-brand-500/10 relative overflow-hidden"
    >
      {/* Rank badge */}
      <div className={`absolute top-4 right-4 w-8 h-8 rounded-full bg-gradient-to-br ${rankBadge}
                       flex items-center justify-center text-xs font-bold text-white shadow-lg`}>
        {rank}
      </div>

      {/* Name */}
      <div className="mb-4">
        <h3 className="text-base font-bold text-text-primary truncate pr-10 capitalize">
          {id.replace(/[_-]/g, ' ')}
        </h3>
        <p className="text-xs text-text-muted mt-0.5">Rank #{rank}</p>
      </div>

      {/* Score bars */}
      <div className="space-y-3 mb-4">
        <ScoreBar
          icon={<Target className="w-3.5 h-3.5" />}
          label="Fit Score"
          value={fit_score}
          color="bg-brand-500"
        />
        <ScoreBar
          icon={<ShieldCheck className="w-3.5 h-3.5" />}
          label="Risk Score"
          value={risk_score}
          color={risk_score < 2.0 ? 'bg-success' : risk_score < 5.0 ? 'bg-warning' : 'bg-danger'}
          invert
        />
        <ScoreBar
          icon={<Award className="w-3.5 h-3.5" />}
          label="Final Score"
          value={final_score}
          color="bg-gradient-to-r from-brand-400 to-brand-600"
          bold
        />
      </div>

      {/* Risk badge */}
      <div className="flex items-center justify-between">
        <span className={`text-xs font-medium px-2.5 py-1 rounded-full ${riskBg} ${riskColor}`}>
          {risk_score < 2.0 ? 'Low Risk' : risk_score < 5.0 ? 'Medium Risk' : 'High Risk'}
        </span>
        <span className="text-xs text-text-muted flex items-center gap-1 group-hover:text-brand-400 transition-colors">
          Details
          <ChevronRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
        </span>
      </div>
    </div>
  );
}

function ScoreBar({ icon, label, value, color, invert, bold }) {
  const isNA = value === 0;
  const pct = isNA ? 0 : Math.min((value / 10) * 100, 100);
  return (
    <div>
      <div className="flex items-center justify-between mb-1">
        <span className={`text-xs flex items-center gap-1.5 ${bold ? 'text-text-primary font-medium' : 'text-text-secondary'}`}>
          {icon} {label}
        </span>
        <span className={`text-xs font-mono ${bold ? 'text-text-primary font-semibold' : 'text-text-muted'}`}>
          {isNA ? 'N/A' : `${value.toFixed(1)} / 10`}
        </span>
      </div>
      <div className="h-1.5 rounded-full bg-surface-alt overflow-hidden">
        <div
          className={`h-full rounded-full ${color} animate-bar`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
