// src/components/Search/ConceptMapVisualizer.tsx

import { ArrowRight, BookText, Stethoscope } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { motion, Variants, Transition } from "framer-motion";

interface SourceConcept {
  ayush_term?: string;
  ayush_code?: string;
}

interface TargetConcept {
  title_norm?: string;
  icd_id?: string;
  definition?: string;
}

interface ConceptMapVisualizerProps {
  source?: SourceConcept;
  target?: TargetConcept;
}

// Correctly typed spring transition
const springTransition: Transition = {
  type: "spring",
  stiffness: 100,
};

// Animation variants for container
const containerVariants: Variants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { staggerChildren: 0.2, delayChildren: 0.1 },
  },
};

// Animation variants for items
const itemVariants: Variants = {
  hidden: { y: 20, opacity: 0 },
  visible: { y: 0, opacity: 1, transition: springTransition },
};

export function ConceptMapVisualizer({
  source,
  target,
}: ConceptMapVisualizerProps) {
  return (
    <TooltipProvider>
      <motion.div
        className="p-6 bg-muted/30 rounded-lg border border-border/50"
        variants={containerVariants}
        initial="hidden"
        animate="visible"
      >
        <div className="grid grid-cols-1 md:grid-cols-[1fr_auto_1fr] items-center gap-4 text-center">
          {/* Source Concept Card */}
          <motion.div
            className="flex flex-col h-full p-4 bg-background border rounded-lg shadow-sm"
            variants={itemVariants}
          >
            <div className="flex items-center gap-3 mb-3">
              <BookText className="w-6 h-6 text-blue-500" />
              <p className="text-sm font-semibold text-muted-foreground">
                Source (NAMASTE)
              </p>
            </div>
            <div className="flex-grow text-left">
              <h3 className="text-lg font-bold text-foreground">
                {source?.ayush_term ?? "—"}
              </h3>
            </div>
            <Tooltip>
              <TooltipTrigger asChild>
                <Badge
                  variant="outline"
                  className="mt-3 font-mono cursor-pointer self-start"
                >
                  {source?.ayush_code ?? "N/A"}
                </Badge>
              </TooltipTrigger>
              <TooltipContent>
                <p>NAMASTE Terminology Code</p>
              </TooltipContent>
            </Tooltip>
          </motion.div>

          {/* Connecting Arrow */}
          {source && target && (
            <motion.div
              className="flex flex-col items-center justify-center py-2 md:py-0"
              variants={itemVariants}
            >
              <div className="p-3 rounded-full bg-gradient-to-br from-primary/20 to-muted">
                <ArrowRight className="w-8 h-8 text-primary" />
              </div>
              <Badge variant="secondary" className="mt-2">
                Maps To
              </Badge>
            </motion.div>
          )}

          {/* Target Concept Card */}
          <motion.div
            className="flex flex-col h-full p-4 bg-background border rounded-lg shadow-sm"
            variants={itemVariants}
          >
            <div className="flex items-center gap-3 mb-3">
              <Stethoscope className="w-6 h-6 text-green-500" />
              <p className="text-sm font-semibold text-muted-foreground">
                Target (ICD-11)
              </p>
            </div>
            <div className="flex-grow text-left">
              <h3 className="text-lg font-bold text-foreground">
                {target?.title_norm ?? "—"}
              </h3>
            </div>
            <Tooltip>
              <TooltipTrigger asChild>
                <Badge
                  variant="outline"
                  className="mt-3 font-mono cursor-pointer self-start"
                >
                  {target?.icd_id ?? "N/A"}
                </Badge>
              </TooltipTrigger>
              <TooltipContent>
                <p>International Classification of Diseases 11 Code</p>
              </TooltipContent>
            </Tooltip>
          </motion.div>
        </div>

        {/* Definition Section */}
        <motion.div className="mt-6 text-left" variants={itemVariants}>
          <h4 className="font-semibold mb-2 text-foreground">
            ICD-11 Definition:
          </h4>
          <p className="text-sm text-muted-foreground/80 leading-relaxed italic border-l-2 border-primary pl-4 py-2">
            {target?.definition ?? "No definition provided."}
          </p>
        </motion.div>
      </motion.div>
    </TooltipProvider>
  );
}
