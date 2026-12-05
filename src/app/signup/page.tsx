import { redirect } from 'next/navigation';

export default function LegacySignupRedirect() {
  redirect('/en/login');
}
