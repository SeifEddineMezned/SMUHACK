'use client';
import React, { useState } from 'react';
import styles from './OutputChoicePanel.module.css';

interface Props {
  onNext: (modality: string) => void;
}

const MODALITIES = [
  {
    id: 'video',
    icon: '🎬',
    label: 'Video explainer',
    description: 'A 2-min narrated animation visualizing how memory is used.',
    recommended: true,
  },
  {
    id: 'slides',
    icon: '📊',
    label: 'Slides',
    description: '5-min visual deck with code blocks. Go at your own pace.',
    recommended: false,
  },
  {
    id: 'podcast',
    icon: '🎧',
    label: 'Audio guide',
    description: 'Conversational explainer. Great for commuting.',
    recommended: false,
  },
];

export default function OutputChoicePanel({ onNext }: Props) {
  const [selected, setSelected] = useState('video');

  return (
    <div className={styles.container}>
      <div className="screen-content" style={{ padding: '60px', gap: '40px' }}>

        <div className={styles.header}>
          <div className="label-eyebrow">Personalized Content</div>
          <h1 className={styles.title}>Choose how you want to learn</h1>
          <p className={styles.subtitle}>
            We've generated the exact lesson you need in three different formats.
          </p>
        </div>

        <div className={styles.cardsRow}>
          {MODALITIES.map(m => (
            <button
              key={m.id}
              className={`clean-card ${styles.card} ${selected === m.id ? styles.cardSelected : ''}`}
              onClick={() => setSelected(m.id)}
            >
              {m.recommended && (
                <div className={styles.recommendedBadge}>AI Recommended</div>
              )}
              <div className={styles.cardIcon}>{m.icon}</div>
              <div className={styles.cardLabel}>{m.label}</div>
              <p className={styles.cardDesc}>{m.description}</p>
              <div className={styles.cardSelectWrapper}>
                <div className={`${styles.selectIndicator} ${selected === m.id ? styles.selectIndicatorActive : ''}`}>
                  {selected === m.id ? '✓ Selected' : 'Select'}
                </div>
              </div>
            </button>
          ))}
        </div>

        <div className={styles.navRow}>
          <button className="btn-primary" onClick={() => onNext(selected)}>
            Start Lesson →
          </button>
        </div>

      </div>
    </div>
  );
}
