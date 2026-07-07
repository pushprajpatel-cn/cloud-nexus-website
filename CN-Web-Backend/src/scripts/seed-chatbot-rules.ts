import "../env.js";
import { chatbotRepository } from "../repositories/chatbot.repository.js";

const rules = [
  {
    intent: "GREETING",
    keywords: ["hello","hi","hey","good morning","good afternoon","good evening","greetings","howdy","start","begin"],
    responses: [{
      text: "Hello! 👋 Welcome to CloudNexus — a leading software development company based in Bhopal, India.\n\nFounded in January 2025, we've delivered 200+ projects across 15+ industries with 90+ in-house engineers.\n\nHow can I help you today?",
      quickReplies: ["Our Services","Get a Quote","Careers","About Us"]
    }],
    priority: 10,
  },
  {
    intent: "SERVICES",
    keywords: ["services","what do you do","offerings","solutions","capabilities","what can you build","technology","expertise","specialization","provide"],
    responses: [{
      text: "CloudNexus offers 20+ services across three categories:\n\n🤖 **Intelligent Automation**\n• AI, ML & Data Science\n• Digital Transformation\n• Cybersecurity & Compliance\n• Technology Consulting\n\n💻 **Software Engineering**\n• Mobile App Development (iOS/Android/Flutter)\n• Web Development (Next.js, React)\n• Software Development & CRM\n• MVP Development\n• Hire Dedicated Developers\n• UI/UX Design\n• SaaS Development\n• IT Consulting\n\n🚀 **Digital Automation**\n• Product Engineering\n• E-Commerce Development\n• Cloud Services (AWS, Azure, GCP)\n• DevOps & Cloud Automation\n• Digital Marketing\n• WordPress Development\n\nWhich service interests you most?",
      quickReplies: ["Mobile Apps","Web Development","AI/ML Solutions","Cloud Services"]
    }],
    priority: 9,
  },
  {
    intent: "PRICING",
    keywords: ["price","pricing","cost","how much","rates","charges","budget","quote","estimate","proposal","fee","affordable","expensive","package"],
    responses: [{
      text: "Our pricing is customized to your project. We offer three flexible engagement models:\n\n💰 **Fixed Price** — Best for defined scope (MVPs, websites). You know the exact cost upfront.\n\n⏱️ **Time & Material** — Best for evolving projects. Pay for actual hours worked.\n\n👥 **Dedicated Team** — Best for ongoing development. Full team as an extension of yours.\n\nBudget ranges we typically work with:\n• < $5,000 (simple projects)\n• $5,000 – $50,000 (mid-range)\n• $50,000+ (enterprise)\n\nBook a free 30-min consultation for a personalized estimate!",
      quickReplies: ["Book Free Consultation","View Our Work","Contact Sales"]
    }],
    priority: 9,
  },
  {
    intent: "CONTACT",
    keywords: ["contact","reach","call","email","phone","talk","speak","get in touch","connect","reach out","support","help","query"],
    responses: [{
      text: "We'd love to connect! 📞\n\n📧 **Email:** work@cloudnexus.in\n📱 **Phone:** +91 87938 30447\n⏰ **Hours:** Mon–Sat, 9 AM – 7 PM IST\n🌐 **Website:** cloudnexus.in\n\n**Our Offices:**\n🏢 Bhopal (HQ) — Plot No 20, Kusturi Arched, Barrai, MP 462042\n🏢 Hyderabad — Hitech City, Telangana\n🏢 Bengaluru — BTM Layout, Karnataka\n\nOr book a free 30-minute strategy session — no commitment needed!",
      quickReplies: ["Book Free Consultation","Email Us","Our Offices"]
    }],
    priority: 9,
  },
  {
    intent: "CAREERS",
    keywords: ["job","jobs","career","careers","hiring","openings","positions","vacancy","apply","work with you","join","opportunity","intern","internship","developer job","designer job"],
    responses: [{
      text: "Great to hear you're interested in joining CloudNexus! 🎯\n\n**Team Stats:**\n• 50+ Team Members\n• 4.8 Glassdoor Rating\n• 5-day work week\n• Work from Bhopal, Hyderabad, or Bengaluru\n\n**Why join us?**\n✅ Competitive salary + performance bonuses\n✅ ₹2 Crore insurance cover\n✅ Free meals (breakfast, lunch, dinner)\n✅ PS5 Chill Room + team outings\n✅ Sponsored certifications & courses\n✅ Merit-based recognition\n\n📬 Email your resume: **hr@cloudnexus.in**\n📋 View openings: cloudnexus.in/resources/career",
      quickReplies: ["View Open Positions","Career Benefits","Contact HR"]
    }],
    priority: 9,
  },
  {
    intent: "ABOUT",
    keywords: ["about","who are you","company","cloudnexus","cloud nexus","your company","information","tell me about","background","history","founded","story","overview"],
    responses: [{
      text: "CloudNexus is a full-service software development company based in Bhopal, India. 🚀\n\n**Founded:** 19 January 2025\n**Headquarters:** Bhopal, India\n**Also in:** Hyderabad & Bengaluru\n\n**By the numbers:**\n• 200+ Projects Delivered\n• 90+ In-house Engineers\n• 15+ Industries Served\n• 98% Client Satisfaction\n• 10+ Global Clients\n\n**What we do:**\nWe specialize in Custom Software, Mobile Apps, Web Development, Cloud Services, AI/ML Solutions, UI/UX Design, DevOps, and SaaS Development.\n\n**Leadership:** Kaustubh Singh (CEO), Yash Singh (CTO), Aryan Patel (CMO)",
      quickReplies: ["Our Services","Our Work","Meet the Team","Get a Quote"]
    }],
    priority: 8,
  },
  {
    intent: "QUOTE_REQUEST",
    keywords: ["quote","get quote","need quote","project","start project","discuss project","build","develop","create","make","need development","help with project","start building","new project","idea"],
    responses: [{
      text: "Let's build something great together! 📋\n\nTo give you an accurate estimate, I need a few details:\n\n1. **Project type** (Web app, Mobile app, AI solution, etc.)\n2. **Key features** you need\n3. **Timeline** you're targeting\n4. **Budget range** (optional)\n\nFill our contact form for a detailed proposal, or book a **free 30-minute strategy session** with our senior architects. No commitment, no cost!\n\n📧 work@cloudnexus.in\n📱 +91 87938 30447",
      quickReplies: ["Book Free Consultation","Fill Contact Form","View Our Services"]
    }],
    priority: 10,
  },
  {
    intent: "TECHNOLOGIES",
    keywords: ["technology","technologies","tech stack","programming","languages","frameworks","tools","platforms","react","node","python","flutter","aws","docker","kubernetes","next.js","typescript"],
    responses: [{
      text: "We work with cutting-edge technologies! 💻\n\n**Frontend:** React, Next.js, TypeScript, Angular, Vue.js, Tailwind CSS\n\n**Backend:** Node.js, Python, Java/Spring Boot, Go, PHP, Django, GraphQL\n\n**Mobile:** React Native, Flutter, Swift (iOS), Kotlin (Android)\n\n**Cloud:** AWS, Microsoft Azure, Google Cloud (GCP)\n\n**DevOps:** Docker, Kubernetes, Terraform, CI/CD, GitHub Actions\n\n**AI/ML:** TensorFlow, PyTorch, scikit-learn, OpenAI, LangChain\n\n**Databases:** PostgreSQL, MongoDB, Redis, MySQL, Firebase\n\n**Design:** Figma, Adobe XD, Sketch\n\nWe pick the best tools for each specific project.",
      quickReplies: ["Mobile Apps","Web Development","AI/ML","Cloud Services"]
    }],
    priority: 7,
  },
  {
    intent: "PORTFOLIO",
    keywords: ["portfolio","work","projects","case studies","examples","clients","previous work","showcase","what have you built","past projects","success stories"],
    responses: [{
      text: "We've delivered 200+ successful projects! 🎯\n\n**Notable Case Studies:**\n• 🏥 **CHORUS** (Google) — Healthcare app, 99.9% uptime, BLE vitals monitoring\n• 🛒 **CartFlow** — AI e-commerce, 38% higher order value\n• 🚛 **FleetTrack** — IoT fleet, 25% fuel cost reduction, 2000+ vehicles\n• 💰 **PayBridge** — Payment gateway, $500M+ annual volume, 99.99% uptime\n• 🏭 **FactoryIQ** — Smart factory, 45% downtime reduction, 1000+ IoT sensors\n• ✈️ **BookWise** — Travel platform, 1M+ bookings/year, 200+ suppliers\n\n**Industries covered:** Healthcare, Fintech, E-Commerce, Logistics, Manufacturing, Education, Real Estate, and 8 more.\n\nVisit cloudnexus.in/our-work for full case studies.",
      quickReplies: ["View All Projects","Our Services","Get a Quote"]
    }],
    priority: 7,
  },
  {
    intent: "LOCATION",
    keywords: ["location","where","address","office","city","country","headquarters","base","india","bhopal","hyderabad","bangalore","bengaluru","physical"],
    responses: [{
      text: "CloudNexus is headquartered in Bhopal, India 📍\n\n**Our Offices:**\n\n🏢 **Bhopal (Headquarters)**\nPlot No 20, Kusturi Arched, Barrai, MP 462042, India\n📱 +91 87938 30447\n\n🏢 **Hyderabad (Development Center)**\nHitech City, Hyderabad, Telangana, India\n📱 +91 87938 30447\n\n🏢 **Bengaluru (Technology Hub)**\n2nd Stage, BTM Layout, Karnataka 560076, India\n📱 +91 87938 30447\n\nWe serve clients globally and work across all time zones!",
      quickReplies: ["Contact Us","Book Free Consultation","Our Services"]
    }],
    priority: 6,
  },
  {
    intent: "INDUSTRIES",
    keywords: ["industry","industries","sector","vertical","healthcare","fintech","ecommerce","logistics","education","manufacturing","real estate","media","travel","oil","banking"],
    responses: [{
      text: "We serve 15+ industries with deep domain expertise! 🏭\n\n• 🏥 Healthcare & Lifesciences\n• 🛒 E-Commerce Solutions\n• 🚛 Transport & Logistics\n• 🤝 Social Networking\n• 🏢 Real Estate\n• 🎓 Education & eLearning\n• 🏦 Banking, Finance & Insurance\n• ✈️ Travel & Hospitality\n• 🏭 Enterprise Retail & Manufacturing\n• ⛽ Oil & Gas\n• 🎬 Media & Entertainment\n• 📦 On Demand Delivery\n• 🔧 Home Service\n• 💳 Fintech\n• 📱 mCommerce\n\nEach solution is tailored to the specific needs, regulations, and challenges of that industry.",
      quickReplies: ["Healthcare IT","Fintech Solutions","E-Commerce","Logistics Apps"]
    }],
    priority: 7,
  },
  {
    intent: "PROCESS",
    keywords: ["process","methodology","agile","how do you work","development process","how you build","sprints","scrum","workflow","approach","step by step","how it works"],
    responses: [{
      text: "We follow a 6-phase Agile development process! ⚡\n\n**01 Discovery & Requirements**\nBusiness analysis, feature specification, scope confirmation\n\n**02 Consolidation & Planning**\nUser stories, user flows, wireframes, information architecture\n\n**03 UI/UX Design**\nHigh-fidelity mockups, interactive prototypes, style guide\n\n**04 Development Sprints**\n2-week agile sprints — design, develop, deploy, QA\n\n**05 Testing & QA**\nUnit, integration, performance, security, and UAT testing\n\n**06 Launch & Support**\nCI/CD deployment, post-launch monitoring, 24/7 support\n\n✅ Compliance: HIPAA, SOC 2, GDPR, PCI-DSS\n🔒 NDA signed before every engagement",
      quickReplies: ["Get a Quote","Book Free Consultation","View Our Work"]
    }],
    priority: 7,
  },
  {
    intent: "SUPPORT",
    keywords: ["support","help","issue","problem","bug","error","not working","assistance","troubleshoot","fix","existing client","technical support"],
    responses: [{
      text: "I'm here to help! 🛟\n\n**For technical support:**\n📧 Email: work@cloudnexus.in\n📱 Phone: +91 87938 30447\n⏰ Hours: Mon–Sat, 9 AM – 7 PM IST\n\n**Support options:**\n• Email support (4-hour response for standard)\n• Phone support (Mon–Fri 9 AM – 6 PM IST)\n• 24/7 support available for enterprise clients on SLA\n\nAre you an existing client with a technical issue, or do you need information about our services?",
      quickReplies: ["Existing Client Support","Service Information","Contact Us"]
    }],
    priority: 8,
  },
  {
    intent: "FREE_CONSULTATION",
    keywords: ["free consultation","consultation","book meeting","schedule call","strategy session","meet","talk to expert","advisor","book a call","schedule meeting","30 minute","free call"],
    responses: [{
      text: "Book your FREE 30-minute strategy session! 🗓️\n\n**What you'll get:**\n✅ Expert session with a senior solutions architect\n✅ Custom project roadmap with milestones & budget estimates\n✅ Technology recommendations for your specific needs\n✅ NDA protected — your ideas are completely safe\n✅ Zero obligation — no strings attached\n\n**How to book:**\n1. Visit cloudnexus.in/resources/free-consultation\n2. Pick a date and time on our Calendly\n3. We review your requirements before the call\n4. Get your custom roadmap during the session!\n\nOr email: work@cloudnexus.in",
      quickReplies: ["Book Now", "Contact Us", "View Our Services"]
    }],
    priority: 10,
  },
  {
    intent: "TIMELINE",
    keywords: ["timeline","how long","duration","time","delivery","deadline","when will it be done","weeks","months","project timeline","eta","quickly","fast","urgent"],
    responses: [{
      text: "Project timelines depend on complexity ⏱️\n\n**Typical Estimates:**\n• Simple website or landing page: 2–4 weeks\n• Mobile app (basic): 4–8 weeks\n• Web application (mid-complexity): 2–4 months\n• Mobile app (full-featured): 3–6 months\n• Enterprise solution: 6–12 months\n• MVP (validate idea fast): 4–8 weeks\n\n**Our methodology:**\n• 2-week Agile sprints\n• Regular demos and check-ins\n• Milestone-based delivery\n• Flexible scope adjustments\n\nShare your project idea and I'll give you a more accurate estimate!",
      quickReplies: ["Get a Quote","Book Free Consultation","Our Services"]
    }],
    priority: 7,
  },
];

async function seed() {
  console.log("[Seed] Seeding chatbot rules from knowledge base…\n");
  let created = 0, skipped = 0, errors = 0;

  for (const rule of rules) {
    try {
      const existing = await chatbotRepository.findRuleByIntent(rule.intent);
      if (existing) { skipped++; console.log(`  ⏭  ${rule.intent} — already exists`); continue; }
      await chatbotRepository.createRule(rule);
      created++;
      console.log(`  ✅  ${rule.intent}`);
    } catch (err) {
      errors++;
      console.error(`  ❌  ${rule.intent}:`, err);
    }
  }

  console.log(`\n  Created: ${created}  |  Skipped: ${skipped}  |  Errors: ${errors}`);
  process.exit(errors > 0 ? 1 : 0);
}

seed();
