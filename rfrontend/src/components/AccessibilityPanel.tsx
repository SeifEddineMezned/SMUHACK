'use client';
import React from 'react';
import styles from './AccessibilityPanel.module.css';

interface Props {
  dyslexia: boolean;
  focus: boolean;
  onDyslexiaToggle: () => void;
  onFocusToggle: () => void;
  onNext: () => void;
}

export default function AccessibilityPanel({ dyslexia, focus, onDyslexiaToggle, onFocusToggle, onNext }: Props) {
  return (
    <div className={styles.container}>
      <div className="screen-content" style={{ padding: '60px', gap: '40px', justifyContent: 'center', alignItems: 'center' }}>
        
        <div className={styles.header}>
          <div className="label-eyebrow">Inclusive Learning</div>
          <h1 className={styles.title}>Adapts to your needs</h1>
          <p className={styles.subtitle}>
            Enable these modes anytime. Watch the interface change instantly.
          </p>
        </div>

        <div className={styles.togglesGrid}>
          
          <div className={`clean-card ${styles.toggleCard} ${dyslexia ? styles.activeCard : ''} primary-focus-card`}>
            <div className={styles.cardHeader}>
              <div className={styles.icon}>Aa</div>
              <button
                className={`${styles.switch} ${dyslexia ? styles.switchOn : ''}`}
                onClick={onDyslexiaToggle}
              >
                <span className={styles.knob}></span>
              </button>
            </div>
            
            <div className={styles.label}>Dyslexia-Friendly Mode</div>
            <p className={styles.desc}>
              Boosts font size and contrast. Reduces paragraph density for easier reading.
            </p>
            
            {dyslexia && (
              <div className={`badge badge-success ${styles.statusBadge}`}>Active: Text enlarged</div>
            )}
          </div>

          <div className={`clean-card ${styles.toggleCard} ${focus ? styles.activeCard : ''} secondary-element`}>
            <div className={styles.cardHeader}>
              <div className={styles.icon}>🎯</div>
              <button
                className={`${styles.switch} ${focus ? styles.switchOn : ''}`}
                onClick={onFocusToggle}
              >
                <span className={styles.knob}></span>
              </button>
            </div>
            
            <div className={styles.label}>Focus Mode (ADHD Support)</div>
            <p className={styles.desc}>
              Hides secondary elements. Emphasizes the single most important card on the screen.
            </p>
            
            {focus && (
              <div className={`badge badge-success ${styles.statusBadge}`}>Active: UI simplified</div>
            )}
          </div>

        </div>

        <div className={styles.navRow}>
          <button className="btn-primary" onClick={onNext}>
            Proceed to Lesson →
          </button>
        </div>

      </div>
    </div>
  );
}
