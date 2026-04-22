import { Trophy, TrendingUp, Users } from 'lucide-react';
import CandidateCard from './CandidateCard';

export default function ResultsDashboard({ data, onSelectCandidate }) {
  const { total_evaluated, top_candidates, unselected_candidates } = data;
  const best = top_candidates?.[0];

  return (
    <section className="space-y-6">
      {/* ── Stats bar ── */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard
          icon={<Users className="w-5 h-5" />}
          label="Evaluated"
          value={total_evaluated}
          color="text-brand-400"
        />
        <StatCard
          icon={<Trophy className="w-5 h-5" />}
          label="Top Candidate"
          value={best?.id?.replace(/_/g, ' ') || '—'}
          color="text-warning"
        />
        <StatCard
          icon={<TrendingUp className="w-5 h-5" />}
          label="Best Score"
          value={best ? `${best.final_score.toFixed(1)} / 10` : '—'}
          color="text-success"
        />
      </div>

      {/* ── Candidate cards ── */}
      <div className="space-y-8">
        <div>
          <h2 className="text-xl font-bold text-text-primary mb-4">
            Top Candidates
          </h2>
          {top_candidates?.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {top_candidates.map((c) => (
                <CandidateCard
                  key={c.id}
                  candidate={c}
                  onClick={() => onSelectCandidate(c)}
                />
              ))}
            </div>
          ) : (
            <p className="text-sm text-text-muted">No top candidates available.</p>
          )}
        </div>

        {unselected_candidates?.length > 0 && (
          <div>
            <h2 className="text-xl font-bold text-text-primary mb-4">
              Other Candidates
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 opacity-80">
              {unselected_candidates.map((c) => (
                <CandidateCard
                  key={c.id}
                  candidate={c}
                  onClick={() => onSelectCandidate(c)}
                />
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}

function StatCard({ icon, label, value, color }) {
  return (
    <div className="glass rounded-xl px-5 py-4 flex items-center gap-4">
      <div className={`${color}`}>{icon}</div>
      <div>
        <p className="text-xs text-text-muted uppercase tracking-wider">{label}</p>
        <p className="text-lg font-bold text-text-primary truncate">{value}</p>
      </div>
    </div>
  );
}
