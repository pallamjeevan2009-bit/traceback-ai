import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { MatchDetailModal } from "../components/MatchDetailModal";
import { RecoveryTrackerModal } from "../components/RecoveryTrackerModal";
import { VerificationModal } from "../components/VerificationModal";
import { AuthProvider } from "../context/AuthContext";
import { LoginPage } from "../pages/AuthPages";
import { BrowseItemsPage } from "../pages/BrowseItemsPage";
import { LandingPage } from "../pages/LandingPage";
import { api } from "../services/api";
import type { MatchRecord, RecoveryCase, VerificationRecord } from "../types";

vi.mock("../services/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
  },
  getImageUrl: (url?: string | null) => url ?? undefined,
}));

const mockedApi = vi.mocked(api);

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
});

describe("LandingPage", () => {
  it("renders hero headline, CTAs, live stats, and interactive FAQ", async () => {
    mockedApi.get.mockResolvedValueOnce({
      data: {
        total_reports: 42,
        lost_reports: 25,
        found_reports: 17,
        ai_matches_identified: 14,
        items_recovered: 9,
        partner_organizations: 3,
      },
    });

    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>
    );

    expect(screen.getByText(/Lost Something\?/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Report Lost Item/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Report Found Item/i })).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("42")).toBeInTheDocument();
      expect(screen.getByText("14")).toBeInTheDocument();
    });

    const faqBtn = screen.getByRole("button", { name: /How do you prevent false claims/i });
    fireEvent.click(faqBtn);
    expect(faqBtn).toHaveAttribute("aria-expanded", "true");
  });
});

describe("LoginPage", () => {
  it("fills seeded demo credentials and displays validation errors on failed login", async () => {
    mockedApi.post.mockRejectedValueOnce(new Error("Invalid email or password."));

    render(
      <AuthProvider>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </AuthProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: "Regular User" }));
    expect(screen.getByLabelText("Email Address")).toHaveValue("student@traceback.ai");

    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Invalid email or password.");
    });
  });
});

describe("BrowseItemsPage", () => {
  it("switches between lost and found tabs and renders privacy notice on found items", async () => {
    mockedApi.get.mockImplementation(async (url: string) => {
      if (url === "/api/lost-items") {
        return {
          data: [
            {
              id: "l1",
              report_code: "LST-1111",
              user_id: "u1",
              item_name: "Black Backpack",
              category: "Bags",
              description: "Lost in library",
              colour: "Black",
              lost_location: "University Library",
              city: "Metro City",
              lost_at: "2026-12-09T09:00:00Z",
              contact_preference: "in_app",
              status: "open",
              images: [],
              created_at: "2026-12-09T09:00:00Z",
            },
          ],
        };
      }
      return {
        data: [
          {
            id: "f1",
            report_code: "FND-2222",
            user_id: "u2",
            item_name: "Found Wallet",
            category: "Wallets",
            description: "Brown wallet",
            colour: "Brown",
            storage_location: "Protected",
            item_condition: "good",
            found_location: "Cafeteria",
            city: "Metro City",
            found_at: "2026-12-09T10:00:00Z",
            status: "available",
            images: [],
            created_at: "2026-12-09T10:00:00Z",
          },
        ],
      };
    });

    render(
      <MemoryRouter>
        <BrowseItemsPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Black Backpack")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: /Found Items/i }));
    expect(screen.getByText("Found Wallet")).toBeInTheDocument();
    expect(screen.getByText(/Private features protected for verification/i)).toBeInTheDocument();
  });
});

describe("Match, Verification, and Recovery Modals", () => {
  it("renders MatchDetailModal breakdown and triggers verification", () => {
    const onStart = vi.fn();
    const match: MatchRecord = {
      id: "m1",
      lost_item_id: "l1",
      found_item_id: "f1",
      image_score: 92,
      text_score: 88,
      category_score: 100,
      colour_score: 100,
      location_score: 90,
      time_score: 95,
      feature_score: 85,
      overall_score: 91.5,
      confidence_tier: "Very High Match",
      matching_attributes: ["Compatible category (Bags / Bags)"],
      differences: [],
      ai_explanation: "High alignment across image and text.",
      status: "pending",
      created_at: "2026-12-09T10:00:00Z",
      lost_item: {
        id: "l1",
        report_code: "LST-1",
        user_id: "u1",
        item_name: "Black Backpack",
        category: "Bags",
        colour: "Black",
        lost_location: "Library",
        city: "Metro City",
        lost_at: "2026-12-09T09:00:00Z",
      },
      found_item: {
        id: "f1",
        report_code: "FND-1",
        user_id: "u2",
        item_name: "Black Backpack",
        category: "Bags",
        colour: "Black",
        description: "Found near desk",
        found_location: "Library",
        city: "Metro City",
        found_at: "2026-12-09T10:00:00Z",
        storage_location: "Protected",
      },
    };

    render(
      <MatchDetailModal
        match={match}
        onClose={vi.fn()}
        onStartVerification={onStart}
        onReject={vi.fn()}
        isClaimant={true}
      />
    );

    expect(screen.getByText(/91.5% · Very High Match/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Start Ownership Verification/i }));
    expect(onStart).toHaveBeenCalledWith("m1");
  });

  it("submits VerificationModal answers and displays verification status", async () => {
    const initial: VerificationRecord = {
      id: "v1",
      match_id: "m1",
      claimant_id: "u1",
      questions: [{ id: "q1", question: "What sticker is inside?" }],
      verification_status: "Pending Verification",
      attempts: 0,
      max_attempts: 3,
      created_at: "2026-12-09T10:00:00Z",
    };

    mockedApi.post.mockResolvedValueOnce({
      data: {
        ...initial,
        verification_status: "Verification Successful",
        confidence_score: 94.0,
        attempts: 1,
      },
    });

    render(
      <VerificationModal verification={initial} onClose={vi.fn()} onUpdated={vi.fn()} />
    );

    fireEvent.change(screen.getByLabelText(/What sticker is inside\?/i), {
      target: { value: "NASA sticker" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Submit Verification/i }));

    await waitFor(() => {
      expect(screen.getByText(/Ownership Verified!/i)).toBeInTheDocument();
    });
  });

  it("renders RecoveryTrackerModal stages and confirms handover", async () => {
    const recovery: RecoveryCase = {
      id: "r1",
      case_code: "RCV-1001",
      match_id: "m1",
      claimant_id: "u1",
      claimant_name: "Maya",
      finder_id: "u2",
      finder_name: "Liam",
      assigned_agent_name: "Sam",
      item_name: "Black Backpack",
      handover_location: "Library Desk",
      suggested_locations: ["Library Desk"],
      recovery_status: "Handover Scheduled",
      claimant_confirmed: false,
      finder_confirmed: false,
      agent_confirmed: false,
      timeline: [],
      messages: [],
      stages: [
        "Match Identified",
        "User Notified",
        "Claim Submitted",
        "Ownership Verification",
        "Verification Approved",
        "Handover Scheduled",
        "Item Handed Over",
        "Recovery Confirmed",
        "Case Closed",
      ],
      created_at: "2026-12-09T10:00:00Z",
    };

    mockedApi.post.mockResolvedValueOnce({
      data: { ...recovery, claimant_confirmed: true, recovery_status: "Item Handed Over" },
    });

    render(
      <RecoveryTrackerModal
        recoveryCase={recovery}
        currentUserId="u1"
        currentUserRole="user"
        onClose={vi.fn()}
        onUpdated={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Confirm Item Return/i }));
    await waitFor(() => {
      expect(mockedApi.post).toHaveBeenCalledWith("/api/recovery/r1/confirm");
    });
  });
});
