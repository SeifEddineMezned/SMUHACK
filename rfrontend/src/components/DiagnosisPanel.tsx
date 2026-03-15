'use client';
import React from 'react';
import { useLiveData } from '../lib/LiveDataContext';
import styles from './DiagnosisPanel.module.css';

interface Props { onNext: () => void; }

export default function DiagnosisPanel({ onNext }: Props) {
  const { diagnosis, loading } = useLiveData();
  const diag = diagnosis;

  return (
    <div className={styles.container}>
      <div className="screen-content" style={{ padding: '60px', gap: '32px' }}>
        
        <div className={styles.header}>
          <div className="label-eyebrow">Root Cause Diagnosis</div>
          <h1 className={styles.title}>Why you are struggling</h1>
          <p className={styles.subtitle}>
            We traced your mistakes back to a missing foundation. You can't master Recursion without it.
          </p>
        </div>

        <div className={styles.mainArea}>
          
          <div className={styles.chainCol}>
            <div className={`clean-card ${styles.nodeCard}`}>
              <span className="badge badge-danger">Root Cause Gap</span>
              <div className={styles.nodeName}>Stack Frames</div>
              <p className={styles.nodeDesc}>Missing mental model of how functions pause in memory.</p>
            </div>
            
            <div className={styles.arrow}>
              ↓ blocks understanding of
            </div>
            
            <div className={`clean-card ${styles.nodeCard} ${styles.targetNode}`}>
              <span className="badge badge-warning">Target Concept</span>
              <div className={styles.nodeName}>Recursion</div>
              <p className={styles.nodeDesc}>Functions calling themselves.</p>
            </div>
          </div>

          <div className={`clean-card ${styles.diagCol} primary-focus-card`}>
            <div className={styles.diagIcon}>🔍</div>
            <div className={styles.diagTitle}>System Diagnosis</div>
            <div className={styles.diagQuote}>
              "Recursion is weak because stack frames are unstable."
            </div>
            <div className={styles.diagText}>
              Reviewing the foundation of stack frames will immediately unlock your understanding of recursion. We've prepared a custom lesson just for this gap.
            </div>
            <div className={styles.confidence}>
              Diagnosis Confidence: <strong>{diag ? Math.round(diag.confidence * 100) : 91}%</strong>
            </div>
          </div>

        </div>

        <div className={styles.navRow}>
          <button className="btn-primary" onClick={onNext}>
            Choose how to catch up →
          </button>
        </div>

      </div>
    </div>
  );
}
