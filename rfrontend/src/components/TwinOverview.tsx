'use client';
import React, { useEffect, useState } from 'react';
import { useLiveData } from '../lib/LiveDataContext';
import styles from './TwinOverview.module.css';

interface Props { onNext: () => void; }

export default function TwinOverview({ onNext }: Props) {
  const { twinBefore, loading } = useLiveData();
  const twin = twinBefore;
  const [masteryAnim, setMasteryAnim] = useState(0);

  useEffect(() => {
    if (!twin || !twin.mastery_vector) return;
    const t = setTimeout(() => {
      setMasteryAnim(Math.round((twin.mastery_vector.recursion || 0) * 100));
    }, 400);
    return () => clearTimeout(t);
  }, [twin]);

  const masteryPct = twin?.mastery_vector ? Math.round((twin.mastery_vector.recursion || 0) * 100) : 0;

  if (loading.twin || !twin) {
    return (
      <div className={styles.container} style={{ display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: '1.2rem' }}>Loading your profile...</p>
      </div>
    );
  }

  return (
    <div className={styles.container}>
      <div className="screen-content" style={{ padding: '60px', gap: '40px' }}>
        
        <div className={styles.header}>
          <div className="label-eyebrow">Academic Profile</div>
          <h1 className={styles.title}>Your current learning state</h1>
          <p className={styles.subtitle}>
            Based on your recent problem sets, we've identified a key area holding you back.
          </p>
        </div>

        <div className={styles.mainContent}>
          
          <div className={`clean-card ${styles.weakCard} primary-focus-card`}>
            <div className={styles.cardTop}>
              <span className="badge badge-warning">Priority Focus</span>
              <span className={styles.cardMeta}>Target: 85%</span>
            </div>
            
            <div className={styles.conceptName}>Recursion</div>
            
            <div className={styles.masteryWrap}>
              <span className={styles.masteryNumber}>{masteryPct}%</span>
              <span className={styles.masteryText}>Current Mastery</span>
            </div>
            
            <div className="progress-track">
              <div 
                className="progress-fill" 
                style={{ width: `${masteryAnim}%`, background: 'var(--color-warning)' }}
              ></div>
            </div>

            <p className={styles.cardDesc}>
              You are struggling to visualize recursive function calls. Let's fix this foundation before moving forward.
            </p>
          </div>

          <div className={styles.sideCards}>
            <div className={`clean-card ${styles.sideCard} secondary-element`}>
              <div className="label-eyebrow">Course Status</div>
              <div className={styles.statusBig}>{twin?.risk_label || 'At Risk'}</div>
              <p className={styles.statusDesc}>
                Falling behind in core logic. Pass probability has dropped to {Math.round((twin?.overall_pass_probability || 0) * 100)}%.
              </p>
            </div>

            <div className={`clean-card ${styles.sideCard} secondary-element`}>
              <div className="label-eyebrow">Next Action</div>
              <div className={styles.actionBig}>Targeted Review</div>
              <p className={styles.statusDesc}>
                We will diagnose the root cause and generate a personalized review session.
              </p>
            </div>
          </div>

        </div>

        <div className={styles.navRow}>
          <button className="btn-primary" onClick={onNext}>
            Diagnose the issue →
          </button>
        </div>

      </div>
    </div>
  );
}
