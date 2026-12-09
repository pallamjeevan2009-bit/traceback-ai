import json
import re
from typing import Any
from sqlalchemy.orm import Session
from app.agents.base import log_agent_execution
from app.ai.embeddings import cosine_similarity, generate_text_embedding
from app.ai.gemini_client import GeminiClient
from app.models import FoundItem, LostItem, Match, OwnershipVerification
from app.security.crypto import decrypt_sensitive, encrypt_sensitive


class OwnershipVerificationAgent:
    """
    Agent 4: Generates item-specific ownership verification questions without
    exposing private found-item features, evaluates answers against encrypted
    reference data, flags suspicious attempts, and escalates uncertain cases.
    """

    NAME = "OwnershipVerificationAgent"

    def create_verification_challenge(
        self,
        db: Session,
        match: Match,
        claimant_id: str,
    ) -> OwnershipVerification:
        def _run() -> OwnershipVerification:
            existing = (
                db.query(OwnershipVerification)
                .filter(
                    OwnershipVerification.match_id == match.id,
                    OwnershipVerification.claimant_id == claimant_id,
                )
                .first()
            )
            if existing:
                return existing

            found: FoundItem = match.found_item
            lost: LostItem = match.lost_item
            private_details = decrypt_sensitive(found.private_features)

            questions = [
                {
                    "id": "q1",
                    "question": f"What specific brand, model, or label is on your {found.category.lower()}?",
                },
                {
                    "id": "q2",
                    "question": "Describe any private identifying marks, stickers, scratches, or internal contents that would not be visible in a general listing.",
                },
                {
                    "id": "q3",
                    "question": f"Approximately where and when did you last have the item near {found.found_location}?",
                },
            ]

            gemini = GeminiClient()
            if gemini.is_available:
                ai_q = gemini.generate_json(
                    "Generate 3 concise ownership verification questions for a claimant trying to prove they own a found item. "
                    "CRITICAL: NEVER reveal or hint at the private details in the questions themselves! "
                    "Return JSON {\"questions\": [{\"id\": \"q1\", \"question\": \"...\"}, ...]}.\n"
                    f"Category: {found.category}, Public name: {found.item_name}, Private details (SECRET): {private_details}"
                )
                if ai_q and isinstance(ai_q.get("questions"), list) and len(ai_q["questions"]) >= 2:
                    questions = ai_q["questions"][:4]

            reference_payload = {
                "brand": found.brand or "",
                "private_features": private_details,
                "found_location": found.found_location,
                "colour": found.colour,
                "item_name": found.item_name,
                "lost_description": lost.description,
            }
            encrypted_ref = encrypt_sensitive(json.dumps(reference_payload))

            verification = OwnershipVerification(
                match_id=match.id,
                claimant_id=claimant_id,
                questions=questions,
                encrypted_reference_data=encrypted_ref,
                verification_status="Pending Verification",
                attempts=0,
                max_attempts=3,
            )
            db.add(verification)
            db.commit()
            db.refresh(verification)
            return verification

        return log_agent_execution(
            db,
            self.NAME,
            "create_verification_challenge",
            f"match:{match.id}",
            _run,
        )

    def evaluate_answers(
        self,
        db: Session,
        verification: OwnershipVerification,
        answers: list[dict[str, str]],
    ) -> OwnershipVerification:
        def _run() -> OwnershipVerification:
            ref = json.loads(decrypt_sensitive(verification.encrypted_reference_data))
            answer_text = " ".join(a.get("answer", "") for a in answers).strip()

            ref_private = (ref.get("private_features") or "").strip()
            ref_brand = (ref.get("brand") or "").strip()
            ref_full = f"{ref_brand} {ref_private} {ref.get('found_location', '')} {ref.get('colour', '')}".strip()

            # Compute semantic & keyword overlap against encrypted private reference
            sem_sim = cosine_similarity(
                generate_text_embedding(answer_text),
                generate_text_embedding(ref_full),
            )
            ref_tokens = set(re.findall(r"[a-z0-9]{3,}", f"{ref_brand} {ref_private}".lower()))
            ans_tokens = set(re.findall(r"[a-z0-9]{3,}", answer_text.lower()))
            stop = {"the", "and", "with", "has", "near", "inside", "there", "this", "that", "item"}
            ref_tokens -= stop
            ans_tokens -= stop
            kw_overlap = (
                len(ref_tokens & ans_tokens) / max(1, len(ref_tokens))
                if ref_tokens
                else 0.5
            )
            brand_bonus = 15.0 if ref_brand and ref_brand.lower() in answer_text.lower() else 0.0

            confidence = min(100.0, round((sem_sim * 55.0) + (kw_overlap * 45.0) + brand_bonus, 2))
            assessment_source = "dev_fallback"
            reasoning = (
                f"Evaluated claimant responses against encrypted reference features "
                f"(semantic={sem_sim:.2f}, keyword_coverage={kw_overlap:.2f})."
            )

            gemini = GeminiClient()
            if gemini.is_available:
                ai_eval = gemini.generate_json(
                    "Compare claimant verification answers against the true private reference details. "
                    "Return JSON {\"confidence_score\": 0-100, \"reasoning\": \"...\", \"recommended_status\": "
                    "\"Verification Successful\" | \"Manual Review Required\" | \"Additional Information Required\" | \"Verification Failed\"}.\n"
                    f"Reference (SECRET): {json.dumps(ref)}\n"
                    f"Claimant Answers: {json.dumps(answers)}"
                )
                if ai_eval and "confidence_score" in ai_eval:
                    confidence = float(ai_eval["confidence_score"])
                    reasoning = ai_eval.get("reasoning", reasoning)
                    assessment_source = "gemini_api"

            verification.submitted_answers = answers
            verification.attempts += 1
            verification.confidence_score = confidence
            verification.ai_assessment = {
                "source": assessment_source,
                "reasoning": reasoning,
                "semantic_similarity": round(sem_sim, 3),
                "keyword_coverage": round(kw_overlap, 3),
            }

            # Never authorize high-risk or uncertain cases solely on AI without review
            if verification.attempts >= verification.max_attempts and confidence < 75.0:
                verification.verification_status = "Verification Failed"
            elif confidence >= 78.0:
                verification.verification_status = "Verification Successful"
            elif confidence >= 50.0:
                verification.verification_status = "Manual Review Required"
            elif verification.attempts < verification.max_attempts:
                verification.verification_status = "Additional Information Required"
            else:
                verification.verification_status = "Verification Failed"

            db.add(verification)
            db.commit()
            db.refresh(verification)
            return verification

        return log_agent_execution(
            db,
            self.NAME,
            "evaluate_verification_answers",
            f"verification:{verification.id}",
            _run,
        )
