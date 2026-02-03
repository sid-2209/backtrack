"use client";

import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useOnboardingStore } from "@/lib/store";
import { Button } from "@/components/ui/button";
import {
  Brain,
  Search,
  Key,
  BarChart3,
  ArrowRight,
  X,
  Sparkles,
  CheckCircle2,
} from "lucide-react";

interface OnboardingStep {
  id: string;
  title: string;
  description: string;
  icon: React.ReactNode;
  target?: string; // CSS selector for highlighting
}

const onboardingSteps: OnboardingStep[] = [
  {
    id: "welcome",
    title: "Welcome to Backtrack",
    description:
      "Your AI-powered visual memory system. Let's take a quick tour to help you get started.",
    icon: <Sparkles className="h-6 w-6" />,
  },
  {
    id: "memories",
    title: "Memory Browser",
    description:
      "Browse, search, and organize all your visual memories. Use natural language to find specific moments.",
    icon: <Brain className="h-6 w-6" />,
    target: '[data-onboarding="memories"]',
  },
  {
    id: "search",
    title: "Semantic Search",
    description:
      "Search with natural language like 'Show me meetings from last week' or 'Find the red car'.",
    icon: <Search className="h-6 w-6" />,
    target: '[data-onboarding="search"]',
  },
  {
    id: "analytics",
    title: "Analytics Dashboard",
    description:
      "Track memory ingestion, API usage, and system performance in real-time.",
    icon: <BarChart3 className="h-6 w-6" />,
    target: '[data-onboarding="analytics"]',
  },
  {
    id: "api-keys",
    title: "API Keys",
    description:
      "Generate API keys to integrate Backtrack with your applications. Full SDK support included.",
    icon: <Key className="h-6 w-6" />,
    target: '[data-onboarding="api-keys"]',
  },
  {
    id: "complete",
    title: "You're All Set!",
    description:
      "Start exploring your visual memories. Press ⌘K anytime to open the command palette.",
    icon: <CheckCircle2 className="h-6 w-6 text-success" />,
  },
];

export function OnboardingTour() {
  const {
    hasCompletedOnboarding,
    currentStep,
    setStep,
    completeStep,
    finishOnboarding,
  } = useOnboardingStore();

  const [isVisible, setIsVisible] = React.useState(false);

  React.useEffect(() => {
    // Small delay to prevent flash on page load
    const timer = setTimeout(() => {
      setIsVisible(!hasCompletedOnboarding);
    }, 500);
    return () => clearTimeout(timer);
  }, [hasCompletedOnboarding]);

  const step = onboardingSteps[currentStep];
  const isLastStep = currentStep === onboardingSteps.length - 1;
  const isFirstStep = currentStep === 0;

  const handleNext = () => {
    completeStep(step.id);
    if (isLastStep) {
      finishOnboarding();
      setIsVisible(false);
    } else {
      setStep(currentStep + 1);
    }
  };

  const handleSkip = () => {
    finishOnboarding();
    setIsVisible(false);
  };

  const handleBack = () => {
    if (!isFirstStep) {
      setStep(currentStep - 1);
    }
  };

  if (!isVisible) return null;

  return (
    <AnimatePresence>
      {isVisible && (
        <>
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 bg-background/80 backdrop-blur-sm"
            onClick={handleSkip}
          />

          {/* Tour Card */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 20 }}
            transition={{ type: "spring", duration: 0.5 }}
            className="fixed left-1/2 top-1/2 z-50 w-full max-w-md -translate-x-1/2 -translate-y-1/2"
          >
            <div className="rounded-xl border bg-card p-6 shadow-lg">
              {/* Close Button */}
              <button
                onClick={handleSkip}
                className="absolute right-4 top-4 rounded-md p-1 text-muted-foreground hover:bg-accent hover:text-foreground transition-colors"
                aria-label="Skip tour"
              >
                <X className="h-4 w-4" />
              </button>

              {/* Progress Indicator */}
              <div className="mb-6 flex gap-1">
                {onboardingSteps.map((_, index) => (
                  <div
                    key={index}
                    className={`h-1 flex-1 rounded-full transition-colors ${
                      index <= currentStep ? "bg-primary" : "bg-muted"
                    }`}
                  />
                ))}
              </div>

              {/* Step Content */}
              <motion.div
                key={step.id}
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -20 }}
                className="space-y-4"
              >
                <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10 text-primary">
                  {step.icon}
                </div>

                <div className="space-y-2">
                  <h2 className="text-xl font-semibold tracking-tight">
                    {step.title}
                  </h2>
                  <p className="text-muted-foreground">{step.description}</p>
                </div>
              </motion.div>

              {/* Navigation */}
              <div className="mt-6 flex items-center justify-between">
                <div className="text-sm text-muted-foreground">
                  {currentStep + 1} of {onboardingSteps.length}
                </div>

                <div className="flex gap-2">
                  {!isFirstStep && (
                    <Button variant="ghost" size="sm" onClick={handleBack}>
                      Back
                    </Button>
                  )}
                  <Button size="sm" onClick={handleNext} className="gap-1">
                    {isLastStep ? "Get Started" : "Next"}
                    {!isLastStep && <ArrowRight className="h-4 w-4" />}
                  </Button>
                </div>
              </div>

              {/* Skip Link */}
              {!isLastStep && (
                <button
                  onClick={handleSkip}
                  className="mt-4 w-full text-center text-sm text-muted-foreground hover:text-foreground transition-colors"
                >
                  Skip tour
                </button>
              )}
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
