export type UserRole = "user" | "admin" | "org_manager" | "recovery_agent";

export interface User {
  id: string;
  full_name: string;
  email: string;
  phone?: string | null;
  role: UserRole;
  organization_id?: string | null;
  email_verified: boolean;
  is_active: boolean;
  deletion_requested: boolean;
  created_at: string;
}

export interface Organization {
  id: string;
  organization_name: string;
  organization_type: string;
  address: string;
  city: string;
  contact_email: string;
  created_at: string;
}

export interface ItemImage {
  id: string;
  image_url: string;
  is_redacted: boolean;
  analysis?: Record<string, unknown> | null;
}

export interface LostItem {
  id: string;
  report_code: string;
  user_id: string;
  organization_id?: string | null;
  item_name: string;
  category: string;
  description: string;
  colour: string;
  brand?: string | null;
  distinctive_features?: string | null;
  lost_location: string;
  city: string;
  lost_at: string;
  contact_preference: string;
  ai_extracted_features?: Record<string, unknown> | null;
  status: string;
  images: ItemImage[];
  created_at: string;
}

export interface FoundItem {
  id: string;
  report_code: string;
  user_id: string;
  organization_id?: string | null;
  item_name: string;
  category: string;
  description: string;
  colour: string;
  brand?: string | null;
  public_features?: string | null;
  private_features?: string | null;
  storage_location: string;
  item_condition: string;
  found_location: string;
  city: string;
  found_at: string;
  ai_extracted_features?: Record<string, unknown> | null;
  status: string;
  images: ItemImage[];
  created_at: string;
}

export interface MatchRecord {
  id: string;
  lost_item_id: string;
  found_item_id: string;
  image_score: number;
  text_score: number;
  category_score: number;
  colour_score: number;
  location_score: number;
  time_score: number;
  feature_score: number;
  overall_score: number;
  confidence_tier: string;
  matching_attributes: string[];
  differences: string[];
  ai_explanation: string;
  status: string;
  created_at: string;
  lost_item: {
    id: string;
    report_code: string;
    user_id: string;
    item_name: string;
    category: string;
    colour: string;
    lost_location: string;
    city: string;
    lost_at: string;
    image_url?: string | null;
  };
  found_item: {
    id: string;
    report_code: string;
    user_id: string;
    item_name: string;
    category: string;
    colour: string;
    description: string;
    found_location: string;
    city: string;
    found_at: string;
    storage_location: string;
    image_url?: string | null;
  };
}

export interface VerificationRecord {
  id: string;
  match_id: string;
  claimant_id: string;
  questions: { id: string; question: string }[];
  submitted_answers?: { id: string; answer: string }[] | null;
  verification_status: string;
  confidence_score?: number | null;
  ai_assessment?: { reasoning?: string } | null;
  attempts: number;
  max_attempts: number;
  reviewer_notes?: string | null;
  created_at: string;
}

export interface RecoveryCase {
  id: string;
  case_code: string;
  match_id: string;
  claimant_id: string;
  claimant_name: string;
  finder_id: string;
  finder_name: string;
  assigned_agent_id?: string | null;
  assigned_agent_name: string;
  item_name: string;
  category?: string | null;
  storage_location?: string | null;
  handover_location?: string | null;
  suggested_locations: string[];
  scheduled_at?: string | null;
  recovery_status: string;
  claimant_confirmed: boolean;
  finder_confirmed: boolean;
  agent_confirmed: boolean;
  timeline: { stage: string; timestamp: string; note: string }[];
  messages: {
    sender_id?: string;
    sender_role: string;
    sender_name: string;
    message: string;
    timestamp: string;
  }[];
  stages: string[];
  created_at: string;
  completed_at?: string | null;
}

export interface NotificationItem {
  id: string;
  title: string;
  message: string;
  notification_type: string;
  related_entity_type?: string | null;
  related_entity_id?: string | null;
  is_read: boolean;
  email_sent: boolean;
  created_at: string;
}

export const ITEM_CATEGORIES = [
  "Mobile Phones",
  "Laptops",
  "Wallets",
  "Identity Cards",
  "Books",
  "Bags",
  "Watches",
  "Jewellery",
  "Keys",
  "Electronic Accessories",
  "Clothing",
  "Documents",
  "Other",
];
