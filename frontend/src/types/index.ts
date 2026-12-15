export interface DashboardMetrics {
  activeEpisodes: string;
  dataFreshnessRate: string;
  suppressionRate: string;
  uiLatency: string;
  eventIntakeRate: number;
  smsDelivered24h: number;
}

export interface HelpQueueTask {
  id?: string;
  task_id?: string;
  opaque_refid?: string;
  opaque_reference?: string;
  applicant_ref?: string;
  applicant_key?: string;
  application_id?: string;
  masked_phone?: string;
  maskedPhone?: string;
  phone?: string;
  contact_route?: string;
  priority?: string;
  status?: 'OPEN' | 'RESOLVED' | 'CANCELLED' | string;
  episodeStatus?: string;
  application_status?: string;
  event_type?: string;
  createdAt?: string;
  created_at?: string;
  updated_at?: string;
  resolved_at?: string;
  age?: number;
  latestSummary?: string;
  source?: string;
  resolution_note?: string;
  note?: string;
  reason?: string;
  [key: string]: unknown;
}

export type QueueFilterStatus = 'OPEN' | 'RESOLVED' | 'CANCELLED' | 'ALL';

export interface FeedbackBanner {
  type: 'success' | 'error';
  message: string;
}

export interface CamundaTask {
  id: string;
  taskDefinitionKey: string;
  name: string;
  assignee?: string;
  created: string;
  opaqueRef: string;
  status: 'PENDING' | 'IN_PROGRESS' | 'COMPLETED';
}

export interface ApplicantDetails {
  opaqueRef: string;
  maskedPhone: string;
  status: string;
  dataAgeSeconds: number;
}

export interface TimerItem {
  id: string;
  opaqueRef: string;
  timeRemaining: string;
  status: string;
  progressPercent: number;
}