'use client';
import React, { useState } from 'react';
import { DEMO_DATA } from '../demo/demoDataLoader';
import styles from './QuizPanel.module.css';

interface Props { onNext: () => void; onScore: (score: number) => void; }

export default function QuizPanel({ onNext, onScore }: Props) {
  const quiz = DEMO_DATA.assessmentResult;
  const questions = quiz.questions;
  const [selected, setSelected] = useState<(number | null)[]>(questions.map(() => null));
  const [submitted, setSubmitted] = useState(false);

  const handleSelect = (qIdx: number, optIdx: number) => {
    if (submitted) return;
    const next = [...selected];
    next[qIdx] = optIdx;
    setSelected(next);
  };

  const allAnswered = selected.every(s => s !== null);

  const handleSubmit = () => {
    if (!allAnswered) return;
    setSubmitted(true);
    const correct = questions.filter((q, i) => selected[i] === q.correct_index).length;
    onScore(correct);
  };

  const correctCount = submitted
    ? questions.filter((q, i) => selected[i] === q.correct_index).length
    : 0;

  return (
    <div className={styles.container}>
      <div className="screen-content" style={{ padding: '60px', gap: '32px' }}>
        
        <div className={styles.topRow}>
          <div className={styles.header}>
            <div className="label-eyebrow">Adaptive Reassessment</div>
            <h1 className={styles.title}>Check your understanding</h1>
          </div>
          {submitted && (
            <div className={styles.scoreBadge}>
              Score: {correctCount}/{questions.length}
            </div>
          )}
        </div>

        <div className={styles.questionsGrid}>
          {questions.map((q, qi) => (
            <div key={q.id} className={`clean-card ${styles.qCard} ${selected[qi] !== null ? styles.qCardAnswered : ''} primary-focus-card`}>
              <div className={styles.qHeader}>
                <span className="badge badge-accent">Q{qi + 1}</span>
                {submitted ? (
                  selected[qi] === q.correct_index 
                    ? <span className="badge badge-success">Correct</span> 
                    : <span className="badge badge-danger">Wrong</span>
                ) : (
                  <span className={styles.qDiff}>Difficulty: {q.difficulty.toFixed(2)}</span>
                )}
              </div>
              <p className={styles.qText}>{q.text}</p>
              <div className={styles.options}>
                {q.options.map((opt, oi) => {
                  const isSelected = selected[qi] === oi;
                  const isCorrect = submitted && oi === q.correct_index;
                  const isWrong = submitted && isSelected && !isCorrect;
                  
                  let optStyle = '';
                  if (isSelected && !submitted) optStyle = styles.optSelected;
                  if (submitted) {
                    if (isCorrect) optStyle = styles.optCorrect;
                    else if (isWrong) optStyle = styles.optWrong;
                    else optStyle = styles.optDisabled;
                  }

                  return (
                    <button
                      key={oi}
                      className={`${styles.option} ${optStyle}`}
                      onClick={() => handleSelect(qi, oi)}
                    >
                      <span className={styles.optLetter}>{String.fromCharCode(65 + oi)}</span>
                      <span className={styles.optText}>{opt}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>

        <div className={styles.navRow}>
          <span className={styles.progress}>
             {selected.filter(s => s !== null).length}/{questions.length} answered
          </span>
          {!submitted ? (
            <button
              className={`btn-primary ${!allAnswered ? styles.disabled : ''}`}
              onClick={handleSubmit}
              disabled={!allAnswered}
            >
              Submit Test
            </button>
          ) : (
             <button className="btn-primary" onClick={onNext}>
               See Twin Updates →
             </button>
          )}
        </div>

      </div>
    </div>
  );
}
