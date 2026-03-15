'use client';
import React from 'react';
import styles from './RoleSelectionScreen.module.css';

interface Props {
  onSelectRole: (role: 'student' | 'professor') => void;
}

export default function RoleSelectionScreen({ onSelectRole }: Props) {
  return (
    <div className={styles.container}>
      <div className={styles.content}>
        <div className={styles.header}>
          <div className="label-eyebrow">Welcome to Digi Twin</div>
          <h1 className={styles.title}>Select your portal</h1>
          <p className={styles.subtitle}>
            Are you exploring the platform as an educator or a learner?
          </p>
        </div>

        <div className={styles.optionsArea}>
          <button 
            className={`clean-card ${styles.roleCard}`}
            onClick={() => onSelectRole('student')}
          >
            <div className={styles.icon}>🎓</div>
            <h2 className={styles.roleTitle}>Student Portal</h2>
            <p className={styles.roleDesc}>
              Experience the personalized learning journey, remediations, and accessibility features.
            </p>
          </button>

          <button 
            className={`clean-card ${styles.roleCard}`}
            onClick={() => onSelectRole('professor')}
          >
            <div className={styles.icon}>👨‍🏫</div>
            <h2 className={styles.roleTitle}>Professor Dashboard</h2>
            <p className={styles.roleDesc}>
              Monitor your classroom's digital twins, track mastery, and identify at-risk students.
            </p>
          </button>
        </div>
      </div>
    </div>
  );
}
