import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
export function transformCodeSystem(codeSystem: any) { 
  const buildNode = (concept: any) => {
    const children = concept.concept?.map(buildNode) || []
    const node: any = {
      code: concept.code,
      definition: concept.definition || "",
      synonyms: concept.designation?.map((d: any) => d.value) || [],
      references: concept.references || []
    }
    if (children.length > 0) {
      return { [concept.display]: Object.assign({}, ...children.map(c => c)) }
    }
    return { [concept.display]: node }
  }

  return Object.assign({}, ...codeSystem.concept.map(buildNode))
}