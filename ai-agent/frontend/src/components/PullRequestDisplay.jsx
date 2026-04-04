import React from "react";
import "./PullRequestDisplay.css";

export default function PullRequestDisplay({ prs }) {
  if (!prs || prs.length === 0) return null;

  const createdCount = prs.filter(p => p.pr_status === 'created').length;
  const failedCount = prs.filter(p => p.pr_status === 'failed').length;

  return (
    <div className="pr-container">
      <div className="pr-header">
        <h2>📋 Approval Results</h2>
        <p className="pr-count">
          {createdCount} created {createdCount !== 1 ? 'PRs' : 'PR'} 
          {failedCount > 0 && ` • ${failedCount} failed`}
        </p>
      </div>

      <div className="pr-list">
        {prs.map((pr, index) => (
          <div key={index} className="pr-card">
            <div className="pr-card-header">
              <span className="pr-index">#{index + 1}</span>
              <span className="repo-name">
                📦 {pr.repo?.split('/').reverse()[0] || 'Repository'}
              </span>
              <span className={`pr-status ${pr.pr_status}`}>
                {pr.pr_status === 'created' ? '✅ Created' : '❌ Failed'}
              </span>
            </div>

            <div className="pr-card-content">
              {pr.pr_status === 'created' && pr.pr ? (
                <>
                  <div className="pr-field">
                    <label>Pull Request:</label>
                    <a 
                      href={pr.pr.html_url} 
                      target="_blank" 
                      rel="noopener noreferrer"
                      className="pr-link"
                    >
                      🔗 {pr.pr.title || 'View PR'}
                    </a>
                  </div>
                  
                  <div className="pr-field">
                    <label>Branch:</label>
                    <code className="branch-name">
                      {pr.pr.head?.ref || 'N/A'}
                    </code>
                  </div>

                  <div className="pr-field">
                    <label>Target:</label>
                    <code className="branch-name">
                      {pr.pr.base?.ref || 'main'}
                    </code>
                  </div>

                  <div className="pr-field">
                    <label>State:</label>
                    <span className={`pr-state ${pr.pr.state}`}>
                      {pr.pr.state || 'open'}
                    </span>
                  </div>

                  <div className="pr-actions">
                    <a
                      href={pr.pr.html_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-view-pr"
                    >
                      👁️ View on GitHub
                    </a>
                  </div>
                </>
              ) : (
                <div className="pr-error">
                  <p>❌ Failed to create PR</p>
                  {pr.pr_error && <code className="error-msg">{pr.pr_error}</code>}
                  <p className="error-hint">Check GitHub token and repository access.</p>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="pr-summary">
        <div className="summary-stats">
          <div className="stat">
            <span className="stat-label">Total:</span>
            <span className="stat-value">{prs.length}</span>
          </div>
          <div className="stat">
            <span className="stat-label">Created:</span>
            <span className="stat-value success">
              {prs.filter(p => p.pr_status === 'created').length}
            </span>
          </div>
          <div className="stat">
            <span className="stat-label">Failed:</span>
            <span className="stat-value error">
              {prs.filter(p => p.pr_status === 'failed').length}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
