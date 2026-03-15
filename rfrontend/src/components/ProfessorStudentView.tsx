'use client';
import React from 'react';
import styles from './ProfessorStudentView.module.css';
import { useLiveData } from '../lib/LiveDataContext';

interface Props {
  onBack: () => void;
}

export default function ProfessorStudentView({ onBack }: Props) {
  const [assigned, setAssigned] = React.useState(false);
  const [loading, setLoading] = React.useState(false);
  
  const { professorDashboard, fetchProfessorDashboard, loading: liveLoading, errors } = useLiveData();

  React.useEffect(() => {
    if (!professorDashboard) {
      fetchProfessorDashboard('student_seif_demo');
    }
  }, [professorDashboard, fetchProfessorDashboard]);

  const dashboardData = professorDashboard;

  const handleAssign = () => {
    setLoading(true);
    setTimeout(() => {
      setLoading(false);
      setAssigned(true);
    }, 1200);
  };

  if (errors.professor) {
    return (
      <div className={styles.container} style={{ alignItems: 'center', justifyContent: 'center', color: 'red' }}>
        <p>Error loading profile: {errors.professor}</p>
        <button onClick={onBack} className={styles.btnBack} style={{ marginTop: '10px' }}>Go Back</button>
      </div>
    );
  }

  if (!dashboardData || liveLoading.professor) {
    return (
      <div className={styles.container} style={{ alignItems: 'center', justifyContent: 'center' }}>
        <p>Loading student profile from AI Backend... (Please wait while ML models initialize)</p>
      </div>
    );
  }

  const { profile, timeline, knowledge_breakdown, insights } = dashboardData;

  return (
    <div className={styles.container}>
      <div className={styles.topbar}>
        <div className={styles.logo}>Digi Twin Educator - Student Profile</div>
        <button className={styles.btnBack} onClick={onBack}>← Back to Dashboard</button>
      </div>

      <div className={styles.content}>
        
        {/* Header Profile */}
        <div className={`clean-card ${styles.profileHeader}`}>
          <div className={styles.avatar}>{profile.avatar}</div>
          <div className={styles.profileInfo}>
            <h1 className={styles.studentName}>{profile.student_name} E.</h1>
            <div className={styles.badges}>
              <span className={`badge ${profile.risk_level === 'High' ? 'badge-danger' : 'badge-success'}`}>Class Risk: {profile.risk_level}</span>
              <span className="badge badge-accent">Pass Prob: {Math.round(profile.pass_probability * 100)}%</span>
            </div>
            <p className={styles.studentBio}>{profile.bio}</p>
          </div>
        </div>

        {/* Dashboard Grid */}
        <div className={styles.grid}>
          
          {/* Progress Timeline Graph */}
          <div className={`clean-card ${styles.card}`}>
            <h2 className={styles.cardTitle}>Mastery Progress Over Time</h2>
            <div className={styles.graphContainer}>
              <svg className={styles.lineGraph} viewBox="0 0 400 200" preserveAspectRatio="none">
                {/* Axes */}
                <line x1="20" y1="180" x2="380" y2="180" stroke="#d1d5db" strokeWidth="2" />
                <line x1="20" y1="180" x2="20" y2="20" stroke="#d1d5db" strokeWidth="2" />
                
                {/* Path representing drop in mastery over recent weeks */}
                <path d="M 20 50 L 100 60 L 180 90 L 260 140 L 340 160" fill="none" stroke="var(--color-danger)" strokeWidth="4" />
                
                {/* Data points */}
                <circle cx="20" cy="50" r="4" fill="var(--color-danger)" />
                <circle cx="100" cy="60" r="4" fill="var(--color-danger)" />
                <circle cx="180" cy="90" r="4" fill="var(--color-danger)" />
                <circle cx="260" cy="140" r="4" fill="var(--color-danger)" />
                <circle cx="340" cy="160" r="4" fill="var(--color-danger)" />
                
                <text x="340" y="150" fontSize="12" fill="var(--color-danger)" fontWeight="bold">Current Gap</text>
              </svg>
              <div className={styles.graphLabels}>
                {timeline.labels.map((label: string, index: number) => (
                  <span key={index}>{label}</span>
                ))}
              </div>
            </div>
            <p className={styles.cardDesc}>Significant drop observed when introducing Call Stacks.</p>
          </div>

          {/* Root Cause Analysis Bars */}
          <div className={`clean-card ${styles.card}`}>
            <h2 className={styles.cardTitle}>Knowledge Tracing Breakdown</h2>
            <div className={styles.barGraph}>
              
              {knowledge_breakdown.map((item: any, idx: number) => {
                let barColor = 'var(--color-success)';
                if (item.status === 'warning') barColor = 'var(--color-warning)';
                if (item.status === 'critical') barColor = 'var(--color-danger)';
                
                return (
                  <div className={styles.barRow} key={idx}>
                    <div className={styles.barLabel}>{item.concept}</div>
                    <div className={styles.barTrack}>
                      <div className={styles.barFill} style={{ width: `${item.mastery * 100}%`, background: barColor }}></div>
                    </div>
                    <div className={styles.barValue}>{Math.round(item.mastery * 100)}%</div>
                  </div>
                );
              })}

            </div>
          </div>

        </div>

        {/* AI Actionable Insights */}
        <div className={`clean-card ${styles.actionCard}`}>
          <div className={styles.actionIcon}>🧠</div>
          <div className={styles.actionInfo}>
            <h2 className={styles.cardTitle}>AI Diagnosis & Intervention</h2>
            <p className={styles.cardDesc}>
              {insights.root_cause}
            </p>
            <p className={styles.cardDesc}>
              {insights.recommended_action}
            </p>
          </div>
          <button 
            className="btn-primary" 
            style={{ alignSelf: 'center' }}
            onClick={handleAssign}
            disabled={assigned || loading}
          >
            {loading ? 'Assigning...' : assigned ? 'Intervention Assigned ✓' : 'Assign Intervention'}
          </button>
        </div>

      </div>
    </div>
  );
}
