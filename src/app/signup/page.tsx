import { permanentRedirect } from 'next/navigation';

export default function LegacySignupRedirect() {
  permanentRedirect('/en/login');
}
