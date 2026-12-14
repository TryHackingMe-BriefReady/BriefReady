import type { ReplyRecord } from "../../../types";

/** Real output of POST /api/analyses/{id}/replies (mock provider): bakery request + sample reply. */
export const BAKERY_REPLY: ReplyRecord = {
  "id": "e065d23f-311a-4a0b-a595-1914cccc812d",
  "version": 2,
  "reply_text": "Thanks for the questions! Our budget is $3000. We would like to launch by 12 March. Our brand colors are navy and white, and we will send the logo. We also want a blog section. Customers should be able to log in to track their orders.",
  "created_at": "2026-12-14T22:34:59.386853",
  "summary": {
    "added_count": 1,
    "changed_count": 0,
    "answered_count": 9,
    "partial_count": 2,
    "contradiction_count": 0,
    "scope_growth_count": 1,
    "open_questions_before": 18,
    "open_questions_after": 9,
    "readiness_before": {
      "status_label": "Needs client clarification before estimating (5 critical open items)",
      "ready_signal": "clarification_needed",
      "confirmed_count": 3,
      "open_critical_count": 5,
      "open_conflict_count": 0,
      "open_unclear_count": 10,
      "open_missing_count": 3
    },
    "readiness_after": {
      "status_label": "Needs client clarification before estimating (2 critical open items)",
      "ready_signal": "clarification_needed",
      "confirmed_count": 6,
      "open_critical_count": 2,
      "open_conflict_count": 0,
      "open_unclear_count": 3,
      "open_missing_count": 3
    }
  },
  "answers": [
    {
      "question_id": "q_466a8243-c6d8-40d8-85fe-ba97990632df",
      "question": "When you mention \"Flexible budget.\", what exact outcome or boundary do you have in mind? Specifically: Clarify exact scope, concrete numbers, or whether this is confirmed for v1.",
      "dimension": "budget",
      "priority": "critical",
      "finding_id": "466a8243-c6d8-40d8-85fe-ba97990632df",
      "kb_id": "web_budget",
      "status": "answered",
      "answer_summary": "Client states: Our budget is $3000.",
      "quote": {
        "text": "Our budget is $3000.",
        "start": 26,
        "end": 46,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "earlier_quotes": [
        "Flexible budget."
      ],
      "note": null
    },
    {
      "question_id": "q_a096d0c4-950d-443e-8d52-1ac1eed13879",
      "question": "When you mention \"Flexible budget\", what exact outcome or boundary do you have in mind? Specifically: No minimum/maximum spending range or fixed cap is stated.",
      "dimension": "budget",
      "priority": "critical",
      "finding_id": "a096d0c4-950d-443e-8d52-1ac1eed13879",
      "kb_id": null,
      "status": "answered",
      "answer_summary": "Client states: Our budget is $3000.",
      "quote": {
        "text": "Our budget is $3000.",
        "start": 26,
        "end": 46,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "earlier_quotes": [
        "Flexible budget"
      ],
      "note": null
    },
    {
      "question_id": "q_d862aae9-7230-4819-bc78-8da4bb3c364f",
      "question": "When you mention \"soon\", what exact outcome or boundary do you have in mind? Specifically: Does not specify an exact launch date or week target.",
      "dimension": "timeline",
      "priority": "critical",
      "finding_id": "d862aae9-7230-4819-bc78-8da4bb3c364f",
      "kb_id": null,
      "status": "answered",
      "answer_summary": "Client states: We would like to launch by 12 March.",
      "quote": {
        "text": "We would like to launch by 12 March.",
        "start": 47,
        "end": 83,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "earlier_quotes": [
        "soon"
      ],
      "note": null
    },
    {
      "question_id": "q_kb_web_timeline",
      "question": "What is your desired launch date or deadline?",
      "dimension": "timeline",
      "priority": "critical",
      "finding_id": null,
      "kb_id": "web_timeline",
      "status": "answered",
      "answer_summary": "Client states: We would like to launch by 12 March.",
      "quote": {
        "text": "We would like to launch by 12 March.",
        "start": 47,
        "end": 83,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "earlier_quotes": [],
      "note": null
    },
    {
      "question_id": "q_db0a9110-422b-45a8-b06f-d92790d1d8aa",
      "question": "When you mention \"Let's make it look modern!\", what exact outcome or boundary do you have in mind? Specifically: Clarify exact scope, concrete numbers, or whether this is confirmed for v1.",
      "dimension": "features",
      "priority": "critical",
      "finding_id": "db0a9110-422b-45a8-b06f-d92790d1d8aa",
      "kb_id": null,
      "status": "partial",
      "answer_summary": "The reply adds a detail but the topic is still open.",
      "quote": {
        "text": "We also want a blog section.",
        "start": 148,
        "end": 176,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "earlier_quotes": [
        "Let's make it look modern!"
      ],
      "note": null
    },
    {
      "question_id": "q_e7377e0d-edb9-44d5-915b-1b398ace7b94",
      "question": "When you mention \"Maybe\", what exact outcome or boundary do you have in mind? Specifically: Confirm whether this item is in v1 scope or deferred.",
      "dimension": "features",
      "priority": "critical",
      "finding_id": "e7377e0d-edb9-44d5-915b-1b398ace7b94",
      "kb_id": null,
      "status": "partial",
      "answer_summary": "The reply adds a detail but the topic is still open.",
      "quote": {
        "text": "We also want a blog section.",
        "start": 148,
        "end": 176,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "earlier_quotes": [
        "Maybe"
      ],
      "note": null
    },
    {
      "question_id": "q_kb_web_cms_editing",
      "question": "Do you need an admin/CMS to edit pages, blog posts, or portfolio items yourself after launch, or will updates be rare?",
      "dimension": "users_roles",
      "priority": "important",
      "finding_id": null,
      "kb_id": "web_cms_editing",
      "status": "answered",
      "answer_summary": "Client states: Customers should be able to log in to track their orders.",
      "quote": {
        "text": "Customers should be able to log in to track their orders.",
        "start": 177,
        "end": 234,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "earlier_quotes": [],
      "note": null
    },
    {
      "question_id": "q_0e28a250-b5c0-4d7f-bbb1-dd603485df39",
      "question": "When you mention \"modern\", what exact outcome or boundary do you have in mind? Specifically: Does not specify layout style, colour palette, typography, or reference sites.",
      "dimension": "ui_ux_style",
      "priority": "important",
      "finding_id": "0e28a250-b5c0-4d7f-bbb1-dd603485df39",
      "kb_id": "web_design_refs",
      "status": "answered",
      "answer_summary": "Client states: Our brand colors are navy and white, and we will send the logo.",
      "quote": {
        "text": "Our brand colors are navy and white, and we will send the logo.",
        "start": 84,
        "end": 147,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "earlier_quotes": [
        "modern"
      ],
      "note": null
    },
    {
      "question_id": "q_fb345ad1-cc1a-4af1-996f-7c93b44c77ab",
      "question": "When you mention \"simple\", what exact outcome or boundary do you have in mind? Specifically: Does not define which pages or workflows are included vs omitted.",
      "dimension": "ui_ux_style",
      "priority": "optional",
      "finding_id": "fb345ad1-cc1a-4af1-996f-7c93b44c77ab",
      "kb_id": null,
      "status": "answered",
      "answer_summary": "Client states: Our brand colors are navy and white, and we will send the logo.",
      "quote": {
        "text": "Our brand colors are navy and white, and we will send the logo.",
        "start": 84,
        "end": 147,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "earlier_quotes": [
        "simple"
      ],
      "note": null
    },
    {
      "question_id": "q_e25eb643-c957-4948-997f-313329e6ea88",
      "question": "When you mention \"clean\", what exact outcome or boundary do you have in mind? Specifically: Subjective aesthetic term without visual references or wireframes.",
      "dimension": "ui_ux_style",
      "priority": "optional",
      "finding_id": "e25eb643-c957-4948-997f-313329e6ea88",
      "kb_id": null,
      "status": "answered",
      "answer_summary": "Client states: Our brand colors are navy and white, and we will send the logo.",
      "quote": {
        "text": "Our brand colors are navy and white, and we will send the logo.",
        "start": 84,
        "end": 147,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "earlier_quotes": [
        "clean"
      ],
      "note": null
    },
    {
      "question_id": "q_a88d3d76-aaa2-4897-80b8-99181563560b",
      "question": "When you mention \"professional\", what exact outcome or boundary do you have in mind? Specifically: Does not specify brand identity, tone, or reference examples.",
      "dimension": "ui_ux_style",
      "priority": "optional",
      "finding_id": "a88d3d76-aaa2-4897-80b8-99181563560b",
      "kb_id": null,
      "status": "answered",
      "answer_summary": "Client states: Our brand colors are navy and white, and we will send the logo.",
      "quote": {
        "text": "Our brand colors are navy and white, and we will send the logo.",
        "start": 84,
        "end": 147,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "earlier_quotes": [
        "professional"
      ],
      "note": null
    },
    {
      "question_id": "q_kb_web_copy_assets",
      "question": "Will you provide the logo, brand guidelines, photography, and written copy, or should copywriting/stock imagery be included?",
      "dimension": "content_ownership",
      "priority": "critical",
      "finding_id": null,
      "kb_id": "web_copy_assets",
      "status": "unanswered",
      "answer_summary": null,
      "quote": null,
      "earlier_quotes": [],
      "note": null
    },
    {
      "question_id": "q_036ac4e7-0e78-46c9-8ec9-cbcbd54cd96a",
      "question": "When you mention \"Need a simple, clean, professional website for our bakery soon.\", what exact outcome or boundary do you have in mind? Specifically: Clarify exact scope, concrete numbers, or whether this is confirmed for v1.",
      "dimension": "platform_devices",
      "priority": "important",
      "finding_id": "036ac4e7-0e78-46c9-8ec9-cbcbd54cd96a",
      "kb_id": null,
      "status": "unanswered",
      "answer_summary": null,
      "quote": null,
      "earlier_quotes": [
        "Need a simple, clean, professional website for our bakery soon."
      ],
      "note": null
    }
  ],
  "changes": [
    {
      "finding_id": "7989afe4-1bbd-456e-9df0-e2f0d36f35b5",
      "kind": "added",
      "dimension": "features",
      "area": "Scope",
      "status": "confirmed",
      "statement": "Specific feature or functional area stated: We also want a blog section.",
      "quote": {
        "text": "We also want a blog section.",
        "start": 148,
        "end": 176,
        "verified": true,
        "match": "exact",
        "version": 2
      },
      "scope_growth": true,
      "before_statement": null,
      "before_quotes": []
    }
  ],
  "contradictions": [],
  "notices": []
};
