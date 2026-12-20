import { permanentRedirect } from 'next/navigation';

export default function LegacyLoginRedirect() {
  permanentRedirect('/en/login');
}
