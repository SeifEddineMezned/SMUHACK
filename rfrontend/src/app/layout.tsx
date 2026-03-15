import type { Metadata } from 'next';
import '../styles/global.css';
import '../styles/accessibility.css';

export const metadata: Metadata = {
  title: 'Digi Twin — Personalized Learning Intelligence',
  description: 'A deterministic demo of the Digi Twin adaptive learning system — showing how personalized digital twins identify root causes, generate targeted content, and track improvement.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500&display=swap"
          rel="stylesheet"
        />
      </head>
      <body>
        {children}
      </body>
    </html>
  );
}
