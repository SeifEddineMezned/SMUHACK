'use client';
import React, { useEffect, useState } from 'react';
import { useLiveData } from '../lib/LiveDataContext';
import styles from './ImprovementPanel.module.css';

interface Props { onRestart: () => void; quizScore: number; }

export default function ImprovementPanel({ onRestart, quizScore }: Props) {
  const { twinBefore, twinAfter } = useLiveData();
  const before = twinBefore;
  const after = twinAfter;
  
  // Start at a struggling state for the demo presentation
  const mastBefore = 34; 
  // Each correct answer gives +6% mastery, capping at 98%
  const mastAfter = Math.min(98, mastBefore + (quizScore * 6));

  const passProbBefore = 52;
  // Each correct answer gives +4% pass probability, capping at 95%
  const passProbAfter = Math.min(95, passProbBefore + (quizScore * 4));
  
  const isSafe = quizScore >= 7;
  const statusBadgeClass = isSafe ? 'badge-success' : 'badge-warning';
  const statusLabel = isSafe ? 'Safe' : 'Review Needed';
  const nextStep = isSafe
    ? (after?.recommended_focus ?? 'Advance to Advanced Recursion Applications')
    : 'Review foundational recursion tracing';

  const [animated, setAnimated] = useState(false);
  const [displayedMast, setDisplayedMast] = useState(mastBefore);
  const [displayedProb, setDisplayedProb] = useState(passProbBefore);

  useEffect(() => {
    let animFrame: number;
    let startTime: number | null = null;

    const animate = (time: number) => {
      if (!startTime) startTime = time;
      const progress = Math.min((time - startTime) / 1000, 1);
      const easeProgress = 1 - Math.pow(1 - progress, 3);
      
      setDisplayedMast(Math.round(mastBefore + (mastAfter - mastBefore) * easeProgress));
      setDisplayedProb(Math.round(passProbBefore + (passProbAfter - passProbBefore) * easeProgress));
      
      if (progress < 1) {
        animFrame = requestAnimationFrame(animate);
      }
    };

    const t = setTimeout(() => {
      setAnimated(true);
      animFrame = requestAnimationFrame(animate);
    }, 600);

    return () => {
      clearTimeout(t);
      if (animFrame) cancelAnimationFrame(animFrame);
    };
  }, [mastBefore, mastAfter]);

  return (
    <div className={styles.container}>
      <div className="screen-content" style={{ padding: '60px', gap: '40px', alignItems: 'center', justifyContent: 'center' }}>
        
        <div className={styles.header}>
          <div className="label-eyebrow">Academic Profile Updated</div>
          <h1 className={styles.title}>
            {isSafe ? "You are back on track." : "More review recommended."}
          </h1>
          <p className={styles.subtitle}>
            {isSafe 
              ? "Targeted review of Stack Frames successfully stabilized your understanding of Recursion."
              : "You've made some progress, but need a bit more practice with Stack Frames to fully stabilize your understanding of Recursion."}
          </p>
        </div>

        <div className={styles.compareArea}>
          
          <div className={styles.metricCard}>
            <div className={styles.metricLabel}>Recursion Mastery</div>
            <div className={styles.metricValue}>
              <span className={styles.oldVal}>{mastBefore}%</span>
              <span className={styles.arrow}>→</span>
              <span className={`${styles.newVal} ${animated ? styles.popPulse : ''}`}>{displayedMast}%</span>
            </div>
            <div className="progress-track" style={{ marginTop: '16px', background: 'var(--color-bg)' }}>
              <div 
                className="progress-fill" 
                style={{ width: `${displayedMast}%` }}
              ></div>
            </div>
          </div>

          <div className={styles.metricCard}>
            <div className={styles.metricLabel}>Course Status</div>
            <div className={styles.metricValue}>
              <span className={`badge badge-danger ${styles.oldBadge}`}>At Risk</span>
              <span className={styles.arrow}>→</span>
              <span className={`badge ${statusBadgeClass} ${styles.newBadge} ${animated ? styles.popPulse : ''}`}>{statusLabel}</span>
            </div>
            <p className={styles.statusDesc}>
              Pass probability increased to <strong>{displayedProb}%</strong>. {isSafe ? "Fully prepared for the next module." : "Additional practice suggested."}
            </p>
          </div>

        </div>

        <div className={`clean-card ${styles.nextBanner}`}>
          <div className={styles.nextIcon}>🚀</div>
          <div className={styles.nextInfo}>
            <div className={styles.nextLabel}>Next Up</div>
            <div className={styles.nextDesc}>{nextStep}</div>
          </div>
          <button className="btn-primary" onClick={onRestart}>
            Finish
          </button>
        </div>

      </div>
    </div>
  );
}
