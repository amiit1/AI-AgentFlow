import type { Metadata } from 'next';
import './globals.css';

import { ThemeProvider } from "@/components/theme-provider";

export const metadata: Metadata = {
  title: 'MediFlow AI | Modern Patient Portal',
  description: 'Production-grade medical appointment management powered by AI.',
  icons: {
    icon: '/mediflow_logo.png',
    shortcut: '/mediflow_logo.png',
    apple: '/mediflow_logo.png',
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet" />
      </head>
      <body className="font-body antialiased selection:bg-primary/20">
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          enableSystem
          disableTransitionOnChange
        >
          {children}
        </ThemeProvider>
      </body>
    </html>
  );
}
