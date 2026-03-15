'use client';
import React, { useState } from 'react';
import styles from './ProfessorDashboard.module.css';

interface Student {
  id: string;
  name: string;
  avatar: string;
  status: 'Safe' | 'At Risk';
  passProb: number;
  weakness: string;
  strongest: string;
}

const STUDENTS: Student[] = [
  { id: 'seif', name: 'Seif E.', avatar: '👦🏽', status: 'At Risk', passProb: 52, weakness: 'Stack Frames → Recursion', strongest: 'Functions & Basics' }
];

interface Props {
  onInspectStudent: (studentId: string) => void;
  onBack: () => void;
}

export default function ProfessorDashboard({ onInspectStudent, onBack }: Props) {
  return (
    <div className={styles.container}>
      <div className={styles.topbar}>
        <div className={styles.logo}>Digi Twin Educator</div>
        <button className={styles.btnBack} onClick={onBack}>← Change Role</button>
      </div>

      <div className={styles.content}>
        <div className={styles.header}>
          <div className="label-eyebrow">Class Overview</div>
          <h1 className={styles.title}>Data Structures & Algorithms</h1>
          <p className={styles.subtitle}>
            1 At Risk student identified.
          </p>
        </div>

        <div className={`clean-card ${styles.dashboardCard}`}>
          <table className={styles.studentsTable}>
            <thead>
              <tr>
                <th>Student</th>
                <th>Course Status</th>
                <th>Pass Prob.</th>
                <th>Critical Weakness</th>
                <th>Strongest Area</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {STUDENTS.map(s => (
                <tr key={s.id} className={s.status === 'At Risk' ? styles.atRiskRow : ''}>
                  <td>
                    <div className={styles.studentNameCol}>
                      <span className={styles.avatar}>{s.avatar}</span>
                      <span className={styles.name}>{s.name}</span>
                    </div>
                  </td>
                  <td>
                    <span className={`badge ${s.status === 'Safe' ? 'badge-success' : 'badge-danger'}`}>
                      {s.status}
                    </span>
                  </td>
                  <td>
                    <strong>{s.passProb}%</strong>
                  </td>
                  <td>
                    <div className={styles.weaknessBadge}>{s.weakness}</div>
                  </td>
                  <td>
                    <span className={styles.strongText}>{s.strongest}</span>
                  </td>
                  <td>
                    {s.status === 'At Risk' ? (
                      <button 
                        className="btn-primary" 
                        style={{ padding: '6px 14px', fontSize: '13px' }}
                        onClick={() => onInspectStudent(s.id)}
                      >
                        Inspect Twin →
                      </button>
                    ) : (
                      <button 
                        style={{ padding: '6px 14px', fontSize: '13px', background: 'transparent', border: '1px solid var(--color-border)', cursor: 'default' }}
                      >
                        View Profile
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
