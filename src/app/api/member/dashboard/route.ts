import { loadDashboard, memberRequest, privateJson } from '@/lib/member/memberDashboard';

export const dynamic = 'force-dynamic';
export const GET = () => memberRequest(async user => privateJson(await loadDashboard(user)));