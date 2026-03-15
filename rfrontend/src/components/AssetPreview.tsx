'use client';
import React, { useState } from 'react';
import { useLiveData } from '../lib/LiveDataContext';
import styles from './AssetPreview.module.css';

interface Props { onNext: () => void; }

export default function AssetPreview({ onNext }: Props) {
  const [tab, setTab] = useState<'video' | 'slides' | 'podcast'>('video');
  const [generating, setGenerating] = useState<Record<string, boolean>>({});
  const { videoSpec, contentSpec, startAssetGeneration, assetGenerationStatus, assetUrls } = useLiveData();
  const video = videoSpec;

  const isGenerating = assetGenerationStatus === 'queued' || assetGenerationStatus === 'running';
  
  const handleGenerate = (modality: string) => {
    // Already running in the background, just show the spinner by switching tabs if needed
    // The UI handles 'isGenerating' globally now.
  };

  return (
    <div className={styles.container}>
      <div className="screen-content" style={{ padding: '60px', gap: '32px' }}>
        
        <div className={styles.topRow}>
          <div className={styles.header}>
            <div className="label-eyebrow">Lesson Generated</div>
            <h1 className={styles.title}>Your personalized materials</h1>
          </div>

          <div className={styles.tabs}>
            <button
              className={`${styles.tab} ${tab === 'video' ? styles.tabActive : ''}`}
              onClick={() => setTab('video')}
            >
              🎬 Video
            </button>
            <button
              className={`${styles.tab} ${tab === 'slides' ? styles.tabActive : ''}`}
              onClick={() => setTab('slides')}
            >
              📊 Slides
            </button>
            <button
              className={`${styles.tab} ${tab === 'podcast' ? styles.tabActive : ''}`}
              onClick={() => setTab('podcast')}
            >
              🎧 Podcast
            </button>
          </div>
        </div>

        <div className={styles.contentArea}>
          {tab === 'video' && (
            <div className={`clean-card ${styles.videoCard}`}>
              {!video ? (
                <div style={{ padding: '40px', textAlign: 'center', color: 'var(--color-text-secondary)' }}>
                  Generating your video spec from the backend...
                </div>
              ) : (
                <>
                  <div className={styles.playerWrapper}>
                    <div className={styles.playerHeader}>
                      <div className={styles.playerTitle}>{video.video_title}</div>
                      <div className={styles.playerControls}>HD • Generated for you</div>
                    </div>
                    {assetUrls && assetUrls['video.mp4'] ? (
                      <video
                        controls
                        autoPlay
                        src={`http://localhost:8000${assetUrls['video.mp4']}`}
                        className={styles.realVideo}
                        style={{ width: '100%', borderRadius: '8px', marginTop: '8px', maxHeight: '260px', background: '#000' }}
                      />
                    ) : (
                      <div className={styles.playerCenter} style={{ height: '260px' }}>
                        {isGenerating ? <div className={styles.spinner}></div> : <button className={styles.playButton} onClick={() => { if (contentSpec) startAssetGeneration(contentSpec); }}>▶</button>}
                        <div className={styles.playerReason}>
                          {isGenerating ? 'Rendering video remotely...' : video.student_reason}
                        </div>
                        {!isGenerating && (
                          <button 
                            className="btn-primary" 
                            style={{marginTop: '20px'}}
                            onClick={() => { if (contentSpec) startAssetGeneration(contentSpec); }}
                          >
                            Generate Video Lesson
                          </button>
                        )}
                      </div>
                    )}
                  </div>

                  <div className={styles.sceneList}>
                    {(video.scenes ?? []).slice(0, 3).map((scene: any, i: number) => (
                      <div key={i} className={styles.sceneRow}>
                        <div className={styles.sceneThumb}>0:{String(scene.start_sec).padStart(2, '0')}</div>
                        <div className={styles.sceneInfo}>
                          <div className={styles.scenePurpose}>{scene.purpose}</div>
                          <div className={styles.sceneNarration}>"{scene.narration}"</div>
                        </div>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>
          )}

          {tab === 'slides' && (
            <div className={`clean-card ${styles.actionPlaceholder}`} style={assetUrls?.['output_presentation.pdf'] ? { padding: '0', overflow: 'hidden' } : {}}>
              {!assetUrls?.['output_presentation.pdf'] ? (
                <>
                  {isGenerating ? (
                    <div className={styles.spinner}></div>
                  ) : (
                    <div className={styles.placeholderIcon}>📊</div>
                  )}
                  <h3 className={styles.placeholderTitle}>
                    {isGenerating ? 'Compiling Slide Deck Remote...' : 'Slide Deck Not Generated'}
                  </h3>
                  <p className={styles.placeholderDesc}>Your video lesson is ready, but the slide deck needs to be compiled.</p>
                  <button 
                    className="btn-primary" 
                    onClick={() => {
                      if (contentSpec) startAssetGeneration(contentSpec);
                    }}
                    disabled={isGenerating}
                  >
                    {isGenerating ? 'Generating...' : 'Generate Slides'}
                  </button>
                </>
              ) : (
                <iframe
                  src={`http://localhost:8000${assetUrls['output_presentation.pdf']}`}
                  title="Generated Slide Deck"
                  style={{
                    width: '100%',
                    height: '480px',
                    border: 'none',
                    borderRadius: '12px',
                    display: 'block',
                  }}
                />
              )}
            </div>
          )}

          {tab === 'podcast' && (
            <div className={`clean-card ${styles.actionPlaceholder}`}>
              {!assetUrls?.['output_podcast.wav'] ? (
                <>
                  {isGenerating ? (
                    <div className={styles.spinner}></div>
                  ) : (
                    <div className={styles.placeholderIcon}>🎧</div>
                  )}
                  <h3 className={styles.placeholderTitle}>
                    {isGenerating ? 'Synthesizing Audio Remotely...' : 'Podcast Not Generated'}
                  </h3>
                  <p className={styles.placeholderDesc}>Synthesize the lesson script into an audio guide?</p>
                  <button 
                    className="btn-primary" 
                    onClick={() => {
                      if (contentSpec) startAssetGeneration(contentSpec);
                    }}
                    disabled={isGenerating}
                  >
                    {isGenerating ? 'Synthesizing Audio...' : 'Generate Podcast'}
                  </button>
                </>
              ) : (
                <>
                  <div className={styles.placeholderIcon} style={{color: 'var(--color-success)'}}>✓</div>
                  <h3 className={styles.placeholderTitle}>Podcast Generated Successfully</h3>
                  <p className={styles.placeholderDesc}>Your conversational audio guide is ready.</p>
                  <audio 
                    controls 
                    src={`http://localhost:8000${assetUrls['output_podcast.wav']}`} 
                    className={styles.audioPlayer}
                    autoPlay
                  />
                </>
              )}
            </div>
          )}
        </div>

        <div className={styles.navRow}>
          <button className="btn-primary" onClick={onNext}>
            Take Assessment →
          </button>
        </div>

      </div>
    </div>
  );
}
