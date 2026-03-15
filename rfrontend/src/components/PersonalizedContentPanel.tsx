'use client';
import React from 'react';
import { useLiveData } from '../lib/LiveDataContext';
import styles from './PersonalizedContentPanel.module.css';

interface Props { onNext: () => void; }

export default function PersonalizedContentPanel({ onNext }: Props) {
  const { contentSpec, loading } = useLiveData();
  const spec = contentSpec;

  return (
    <div className={styles.container}>
      <div className="screen-content" style={{ padding: '60px', gap: '32px' }}>
        
        <div className={styles.header}>
          <div className="label-eyebrow">Lesson Generation</div>
          <h1 className={styles.title}>Your personalized lesson</h1>
          <p className={styles.subtitle}>
            We built this exactly for you, focusing only on what you need to master.
          </p>
        </div>

        <div className={styles.mainGrid}>
          
          <div className={`clean-card ${styles.reasonCard} primary-focus-card`}>
            <div className={styles.icon}>🎯</div>
            <h2 className={styles.cardHeading}>Why this lesson?</h2>
            <p className={styles.cardBody}>
              {spec?.generation_metadata?.generated_for_reason ?? 'Generating personalized lesson plan...'}
            </p>
            
            <div className={styles.divider}></div>
            
            <h3 className={styles.subHeading}>Targeted Misconception</h3>
            <div className={`badge badge-warning ${styles.misconception}`}>
              {spec?.pedagogical_strategy?.targeted_misconceptions?.[0] ?? 'Stack unwinding during recursion'}
            </div>
          </div>

          <div className={styles.sideStack}>
            <div className={`clean-card ${styles.sideCard} secondary-element`}>
              <div className={styles.iconSmall}>🧠</div>
              <h3 className={styles.subHeading}>Goal</h3>
              <p className={styles.cardBodySmall}>
                {spec?.pedagogical_strategy?.remediation_goal ?? 'Anchor the mental model of stack frames before returning to recursion.'}
              </p>
            </div>

            <div className={`clean-card ${styles.sideCard} secondary-element`}>
              <div className={styles.iconSmall}>📈</div>
              <h3 className={styles.subHeading}>Expected Outcome</h3>
              <p className={styles.cardBodySmall}>
                Next: {spec?.expected_outcomes?.next_concept_if_successful ?? 'Recursion mastery ≥ 80%'}
              </p>
            </div>
          </div>

        </div>

        <div className={styles.navRow}>
          <button className="btn-primary" onClick={onNext}>
            View the lesson →
          </button>
        </div>

      </div>
    </div>
  );
}
