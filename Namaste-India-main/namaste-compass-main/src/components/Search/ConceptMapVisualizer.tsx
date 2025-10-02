import { BookText, Stethoscope } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { motion } from "framer-motion";

// Props
interface ConceptMapVisualizerProps {
  source: any;
  target: any;
}

// Node style
const nodeStyle =
  "px-4 py-2 bg-blue-200 rounded-xl shadow-md flex items-center gap-2 text-base font-medium";

export function ConceptMapVisualizer({
  source,
  target,
}: ConceptMapVisualizerProps) {
  if (!source || !target)
    return (
      <p className="text-muted-foreground">No concept mapping available.</p>
    );

  return (
    // The layout is simplified to use a flex gap for spacing
    <div className="flex justify-center items-center py-10 gap-4">
      {/* Source Node */}
      <motion.div
        initial={{ opacity: 0, x: -30 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.4 }}
      >
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <Badge className={nodeStyle}>
                <Stethoscope className="w-5 h-5" />
                {source.ayush_term || "Source Term"}
              </Badge>
            </TooltipTrigger>
            <TooltipContent side="bottom" className="max-w-xs">
              <p className="font-semibold">NAMASTE Term</p>
              <p>{source.ayush_term}</p>
              {source.long_definition && (
                <p className="text-xs text-muted-foreground mt-1">
                  {source.long_definition}
                </p>
              )}
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      </motion.div>

      {/* --- REVISED Curved Connector --- */}
      <motion.svg
        width="140"
        height="50"
        viewBox="0 0 140 50"
        fill="none"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.5, delay: 0.4 }}
      >
        <defs>
          <marker
            id="arrowhead"
            viewBox="0 0 10 10"
            refX="3"
            refY="5"
            markerWidth="6"
            markerHeight="6"
            orient="auto-start-reverse"
          >
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#db2626e0" />
          </marker>
        </defs>
        {/* The animated path */}
        <motion.path
          d="M 10 25 Q 70 0 130 25" // A smoother quadratic curve
          stroke="rgba(221, 36, 36, 0.85)" /* blue-500 */
          strokeWidth="2.5"
          fill="transparent"
          markerEnd="url(#arrowhead)"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 0.8, delay: 0.5 }}
        />
      </motion.svg>

      {/* Target Node (ml-32 class removed) */}
      <motion.div
        initial={{ opacity: 0, x: 30 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.4, delay: 0.2 }}
      >
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <Badge className={nodeStyle}>
                <BookText className="w-5 h-5" />
                {target.title_norm || "ICD Match"}
              </Badge>
            </TooltipTrigger>
            <TooltipContent side="bottom" className="max-w-xs">
              <p className="font-semibold">ICD Concept</p>
              <p>{target.title_norm}</p>
              {target.definition && (
                <p className="text-xs text-muted-foreground mt-1">
                  {target.definition}
                </p>
              )}
              <p className="text-xs mt-2">
                Confidence:{" "}
                {target.final_score != null
                  ? (target.final_score * 100).toFixed(1) + "%"
                  : "N/A"}
              </p>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      </motion.div>
    </div>
  );
}