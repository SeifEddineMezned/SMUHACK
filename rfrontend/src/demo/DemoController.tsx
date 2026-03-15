'use client';
import React, { useState, useCallback, useEffect } from 'react';
import styles from './DemoController.module.css';

import WelcomeScreen from '../components/WelcomeScreen';
import TwinOverview from '../components/TwinOverview';
import DiagnosisPanel from '../components/DiagnosisPanel';
import OutputChoicePanel from '../components/OutputChoicePanel';
import AccessibilityPanel from '../components/AccessibilityPanel';
import PersonalizedContentPanel from '../components/PersonalizedContentPanel';
import AssetPreview from '../components/AssetPreview';
import QuizPanel from '../components/QuizPanel';
import ImprovementPanel from '../components/ImprovementPanel';
import RoleSelectionScreen from '../components/RoleSelectionScreen';
import ProfessorDashboard from '../components/ProfessorDashboard';
import ProfessorStudentView from '../components/ProfessorStudentView';
import { LiveDataProvider, useLiveData, STUDENT_ID, TARGET_CONCEPT } from '../lib/LiveDataContext';

const TOTAL_SCREENS = 9;

const LOAD_MESSAGES = [
  "",
  "Analyzing recent progress...",
  "Tracing root cause dependency...",
  "Evaluating learning preferences...",
  "Loading interface preferences...",
  "Generating personalized lesson...",
  "Compiling media assets...",
  "Preparing adaptive reassessment...",
  "Updating digital twin...",
];

// Inner component so it can access the LiveDataContext
function DemoApp() {
  const {
    fetchDiagnosis, fetchContent, fetchAssessment, handleSubmitAssessment, fetchProfessorDashboard
  } = useLiveData();

  const [appMode, setAppMode] = useState<'role_select' | 'professor' | 'professor_student' | 'student'>('role_select');
  const [currentScreen, setCurrentScreen] = useState(0);
  const [transitionState, setTransitionState] = useState<'active' | 'exiting' | 'loading'>('active');
  const [quizScore, setQuizScore] = useState(0);
  const [dyslexia, setDyslexia] = useState(false);
  const [focus, setFocus] = useState(false);

  useEffect(() => {
    const body = document.body;
    if (dyslexia) body.classList.add('dyslexia-mode');
    else body.classList.remove('dyslexia-mode');
    if (focus) body.classList.add('focus-mode');
    else body.classList.remove('focus-mode');
  }, [dyslexia, focus]);

  // Navigate + trigger backend fetches at key screens
  const goToScreen = useCallback((idx: number) => {
    setTransitionState('exiting');
    setTimeout(() => {
      setTransitionState('loading');

      // Trigger backend calls as the user progresses
      if (idx === 2) fetchDiagnosis(STUDENT_ID, TARGET_CONCEPT);
      if (idx === 5) fetchContent(STUDENT_ID, TARGET_CONCEPT, 'video');
      if (idx === 7) fetchAssessment(STUDENT_ID, TARGET_CONCEPT);

      const loadTime = idx === 5 || idx === 8 ? 1800 : 1000;
      setTimeout(() => {
        setCurrentScreen(idx);
        setTransitionState('active');
        window.scrollTo(0, 0);
      }, loadTime);
    }, 400);
  }, [fetchDiagnosis, fetchContent, fetchAssessment]);

  const goNext = useCallback(() => {
    if (currentScreen < TOTAL_SCREENS - 1) goToScreen(currentScreen + 1);
  }, [currentScreen, goToScreen]);

  const goPrev = useCallback(() => {
    if (currentScreen > 0) goToScreen(currentScreen - 1);
  }, [currentScreen, goToScreen]);

  const restart = useCallback(() => {
    goToScreen(0);
    setAppMode('role_select');
  }, [goToScreen]);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'ArrowRight') goNext();
      if (e.key === 'ArrowLeft') goPrev();
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [goNext, goPrev]);

  const renderScreen = () => {
    switch (currentScreen) {
      case 0: return <WelcomeScreen onNext={goNext} />;
      case 1: return <TwinOverview onNext={goNext} />;
      case 2: return <DiagnosisPanel onNext={goNext} />;
      case 3: return <OutputChoicePanel onNext={goNext} />;
      case 4: return (
        <AccessibilityPanel
          dyslexia={dyslexia}
          focus={focus}
          onDyslexiaToggle={() => setDyslexia(!dyslexia)}
          onFocusToggle={() => setFocus(!focus)}
          onNext={goNext}
        />
      );
      case 5: return <PersonalizedContentPanel onNext={goNext} />;
      case 6: return <AssetPreview onNext={goNext} />;
      case 7: return <QuizPanel onNext={goNext} onScore={setQuizScore} />;
      case 8: return <ImprovementPanel onRestart={restart} quizScore={quizScore} />;
      default: return null;
    }
  };

  if (appMode === 'role_select') {
    return <RoleSelectionScreen onSelectRole={(role) => {
      setAppMode(role);
      setCurrentScreen(0);
      if (role === 'professor') fetchProfessorDashboard(STUDENT_ID);
    }} />;
  }

  if (appMode === 'professor') {
    return (
      <ProfessorDashboard
        onInspectStudent={() => setAppMode('professor_student')}
        onBack={() => setAppMode('role_select')}
      />
    );
  }

  if (appMode === 'professor_student') {
    return <ProfessorStudentView onBack={() => setAppMode('professor')} />;
  }

  return (
    <div className={styles.root}>
      {transitionState === 'loading' && (
        <div className={styles.loadingScreen}>
          <div className={styles.spinner}></div>
          <p className={styles.loadingText}>{LOAD_MESSAGES[currentScreen + 1] || LOAD_MESSAGES[currentScreen]}</p>
        </div>
      )}
      <div className={`screen-wrapper ${transitionState === 'active' ? 'active' : 'exiting'}`}>
        {renderScreen()}
      </div>
    </div>
  );
}

// Wrap everything in the LiveDataProvider
export default function DemoController() {
  return (
    <LiveDataProvider>
      <DemoApp />
    </LiveDataProvider>
  );
}
