export interface SampleRequest {
  id: string;
  label: string;
  description: string;
  text: string;
}

export const SAMPLE_REQUESTS: SampleRequest[] = [
  {
    id: "canonical_vague",
    label: "Vague One-Liner (“Build a modern website quickly”)",
    description: "Classic ambiguous prompt missing scope, pages, content, and deadline.",
    text: "Build a modern website quickly",
  },
  {
    id: "whatsapp_pitch",
    label: "Vague WhatsApp Pitch (Bakery)",
    description: "Casual chat message with subjective adjectives and flexible budget.",
    text: "Hey! Need a simple, clean, professional website for our bakery soon. Flexible budget. Maybe a gallery and contact form so people can reach us. Let's make it look modern!",
  },
  {
    id: "contradictory_dump",
    label: "Contradictory Feature Dump",
    description: "Conflicting statements between a static landing page and full login/payments.",
    text: "Keep it a simple 1-page static landing page with no backend. Customers must log in to their account dashboard and pay online via Stripe. We also need an admin panel to manage orders. Launch ASAP.",
  },
  {
    id: "detailed_no_budget",
    label: "Detailed Request (No Budget)",
    description: "Clear e-commerce features and 6-week timeline, but budget and refunds omitted.",
    text: "We are launching an online store to sell custom cakes and gift boxes. Customers need product catalog browsing, shopping cart, and checkout with UPI or credit card. Staff need an admin dashboard to update order statuses. Launch in 6 weeks.",
  },
];
