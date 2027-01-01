import App from './App';
import { ToastProvider } from './components/ui/toast';
import { LocaleProvider } from './i18n';

export function Root() {
  return (
    <LocaleProvider>
      <ToastProvider>
        <App />
      </ToastProvider>
    </LocaleProvider>
  );
}
