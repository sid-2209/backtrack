# Backtrack Enterprise Console

A sleek, minimalist admin dashboard for the Backtrack VLM Memory Layer, inspired by Notion and Augment Code's elegant design philosophy.

## Features

### Core Pages

- **Dashboard** - Real-time overview of memory system health, statistics, and recent activity
- **Memory Browser** - Visual grid/list view of all stored memories with filtering and search
- **Scene Graphs** - Interactive visualization of object relationships in memories
- **Video Timeline** - Temporal navigation through video memories
- **Analytics** - Detailed usage metrics and insights
- **API Keys** - Secure management of API credentials
- **Compliance Center** - SOC 2, GDPR, HIPAA compliance monitoring and audit logs

### Design Principles

- **Clarity**: Clean typography, generous whitespace, focused layouts
- **Responsiveness**: Full mobile support with adaptive layouts
- **Accessibility**: WCAG 2.1 AA compliant, keyboard navigation, screen reader support
- **Performance**: Optimized loading with skeletons, lazy loading, and code splitting
- **Dark Mode**: System-aware theme with manual override

## Tech Stack

- **Framework**: Next.js 14+ with App Router
- **Styling**: Tailwind CSS with custom design tokens
- **Components**: Radix UI primitives (shadcn/ui patterns)
- **State**: Zustand for client state, TanStack Query for server state
- **Charts**: Recharts for data visualization
- **Graphs**: React Force Graph for scene graph visualization
- **Motion**: Framer Motion for subtle animations

## Getting Started

```bash
# Install dependencies
npm install

# Start development server
npm run dev

# Build for production
npm run build

# Start production server
npm start
```

## Project Structure

```
src/
├── app/                    # Next.js App Router pages
│   ├── (dashboard)/       # Dashboard layout group
│   │   ├── dashboard/     # Main dashboard
│   │   ├── memories/      # Memory browser
│   │   ├── scene-graphs/  # Graph visualization
│   │   ├── analytics/     # Analytics dashboard
│   │   └── settings/      # Settings pages
│   ├── layout.tsx         # Root layout
│   └── providers.tsx      # React context providers
├── components/
│   ├── ui/                # Base UI components
│   └── layout/            # Layout components (sidebar, header)
├── lib/
│   ├── api.ts             # API client
│   ├── store.ts           # Zustand stores
│   └── utils.ts           # Utility functions
└── styles/
    └── globals.css        # Global styles & CSS variables
```

## Design System

### Colors

The design system uses CSS custom properties for theming:

```css
:root {
  --background: 0 0% 100%;
  --foreground: 0 0% 9%;
  --primary: 0 0% 9%;
  --secondary: 0 0% 96.1%;
  --muted: 0 0% 96.1%;
  --accent: 0 0% 96.1%;
  --destructive: 0 84.2% 60.2%;
  --success: 142 76% 36%;
  --warning: 38 92% 50%;
}
```

### Typography

- **Font**: Inter / Geist Sans (system fallback)
- **Scale**: Tailwind's default type scale
- **Line Height**: Optimized for readability

### Components

All components follow these principles:

1. **Composable**: Built from small, reusable primitives
2. **Accessible**: Full keyboard and screen reader support
3. **Consistent**: Unified spacing, colors, and interactions
4. **Animated**: Subtle transitions for feedback

## API Integration

The console connects to the Backtrack API Gateway:

```typescript
import { api } from "@/lib/api";

// Memories
const memories = await api.getMemories({ page: 1, limit: 20 });
const results = await api.queryMemories("person near desk");

// Analytics
const stats = await api.getMemoryStats();

// Compliance
const report = await api.getComplianceReport({ standard: "soc2" });
```

## Environment Variables

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Deployment

### Docker

```bash
docker build -t backtrack-console .
docker run -p 3100:3100 backtrack-console
```

### Kubernetes

The console can be deployed as part of the Backtrack Helm chart or standalone.

## Contributing

1. Follow the existing code style
2. Write meaningful commit messages
3. Add tests for new features
4. Update documentation

## License

MIT License - See LICENSE file for details
