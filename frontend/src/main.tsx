import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { ToastProvider } from './components/ui/toast';
import { LanguageGate } from './components/LanguageGate';
import { LocaleProvider } from './i18n';
import './index.css';

const container = document.getElementById('root');
if (!container) throw new Error('Root container #root was not found');

createRoot(container).render(
  <StrictMode>
    <LocaleProvider>
      <ToastProvider>
        <LanguageGate><App /></LanguageGate>
      </ToastProvider>
    </LocaleProvider>
  </StrictMode>,
);
