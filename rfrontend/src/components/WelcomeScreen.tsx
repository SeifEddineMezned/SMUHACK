'use client';
import React from 'react';
import styles from './WelcomeScreen.module.css';

interface Props {
  onNext: () => void;
}

export default function WelcomeScreen({ onNext }: Props) {
  return (
    <div className={styles.container}>
      <div className="screen-content" style={{ justifyContent: 'center', alignItems: 'center' }}>
        <div className={styles.inner}>
          
          <div className={styles.brandBadge}>
            <span className={styles.brandDot}></span>
            <span>Digi Twin</span>
          </div>

          <h1 className={styles.heading}>
            Welcome back,{' '}
            <span className={styles.nameHighlight}>Seif.</span>
          </h1>

          <p className={styles.subtitle}>
            Your learning plan has been updated to address a recent structural gap in your understanding.
          </p>

          <button className={`btn-primary ${styles.cta}`} onClick={onNext}>
            Start Learning
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 12h14M12 5l7 7-7 7"/>
            </svg>
          </button>

        </div>
      </div>
    </div>
  );
}
