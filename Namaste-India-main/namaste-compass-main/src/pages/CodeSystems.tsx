import { useState, useEffect } from "react"
import { ChevronRight, ChevronDown, FileText, BookOpen } from "lucide-react"
import { Header } from "@/components/Layout/Header"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { transformCodeSystem } from "@/lib/utils"

// Define component interface and function outside the main component
interface TreeNodeProps {
  name: string
  data: any
  level: number
  onSelect: (term: any) => void
}

function TreeNode({ name, data, level, onSelect }: TreeNodeProps) {
  // CHANGE 1: All nodes are now collapsed by default.
  const [isExpanded, setIsExpanded] = useState(false);
  const hasChildren = typeof data === 'object' && !data.code
  const isLeaf = data.code

  const handleClick = () => {
    if (isLeaf) {
      onSelect({ name, ...data })
    } else {
      setIsExpanded(!isExpanded)
    }
  }

  return (
    <div>
      <div 
        className={`flex items-center gap-2 p-2 rounded cursor-pointer transition-colors hover:bg-muted/50 ${
          isLeaf ? 'text-primary hover:bg-primary/10' : ''
        }`}
        style={{ paddingLeft: `${level * 20 + 8}px` }}
        onClick={handleClick}
      >
        {hasChildren && (
          isExpanded ? 
            <ChevronDown className="w-4 h-4 text-muted-foreground" /> :
            <ChevronRight className="w-4 h-4 text-muted-foreground" />
        )}
        {isLeaf && <FileText className="w-4 h-4 text-primary" />}
        {!hasChildren && !isLeaf && <BookOpen className="w-4 h-4 text-muted-foreground" />}
        <span className={`text-sm ${isLeaf ? 'font-medium' : ''}`}>{name}</span>
        {isLeaf && <Badge variant="outline" className="ml-auto text-xs">{data.code}</Badge>}
      </div>
      
      {hasChildren && isExpanded && (
        <div>
          {Object.entries(data).map(([key, value]) => (
            <TreeNode
              key={key}
              name={key}
              data={value}
              level={level + 1}
              onSelect={onSelect}
            />
          ))}
        </div>
      )}
    </div>
  )
}

// Single, correct definition for the CodeSystems component
export default function CodeSystems() {
  const [selectedTerm, setSelectedTerm] = useState<any>(null)
  const [activeTab, setActiveTab] = useState("ayurveda")
  const [hierarchies, setHierarchies] = useState<any>({
    ayurveda: null,
    siddha: null,
    unani: null,
  })

 useEffect(() => {
    const loadData = async () => {
      try {
        const [ayurvedaRes, siddhaRes, unaniRes] = await Promise.all([
          fetch("/data/ayurveda_codesystem.json"),
          fetch("/data/siddha_codesystem.json"),
          fetch("/data/unani_codesystem.json")
        ]);

        if (!ayurvedaRes.ok) throw new Error("Ayurveda file not found");
        if (!siddhaRes.ok) throw new Error("Siddha file not found");
        if (!unaniRes.ok) throw new Error("Unani file not found");

        const [ayurveda, siddha, unani] = await Promise.all([
          ayurvedaRes.json(),
          siddhaRes.json(),
          unaniRes.json()
        ]);

        setHierarchies({
          ayurveda: transformCodeSystem(ayurveda),
          siddha: transformCodeSystem(siddha),
          unani: transformCodeSystem(unani),
        });
        
      } catch (error) {
        console.error("Failed to load all code systems:", error);
      }
    };

    loadData();
  }, []);
  
  const getHierarchyData = () => {
    switch (activeTab) {
      case "ayurveda": return hierarchies.ayurveda
      case "siddha": return hierarchies.siddha
      case "unani": return hierarchies.unani
      default: return null
    }
  }
  
  const currentHierarchy = getHierarchyData();

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <div className="pt-16">
        <div className="container mx-auto px-4 py-8">
          <div className="mb-8">
            <h1 className="text-3xl font-bold text-foreground mb-2">CodeSystems Explorer</h1>
            <p className="text-muted-foreground">
              Browse traditional medicine terminology hierarchies in a structured format
            </p>
          </div>

          <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
            <TabsList className="grid w-full grid-cols-3 max-w-md">
              <TabsTrigger value="ayurveda">Ayurveda</TabsTrigger>
              <TabsTrigger value="siddha">Siddha</TabsTrigger>
              <TabsTrigger value="unani">Unani</TabsTrigger>
            </TabsList>

            <div className="grid lg:grid-cols-2 gap-8">
              {/* Tree Explorer */}
              <div>
                {/* CHANGE 2: Added flexbox classes to constrain the content height */}
                <Card className="card-medical h-[600px] flex flex-col">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <BookOpen className="w-5 h-5" />
                      Terminology Hierarchy
                    </CardTitle>
                    <CardDescription>
                      Expand categories to explore {activeTab} terminology structure
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="overflow-y-auto">
                    <div className="space-y-1">
                      {currentHierarchy ? (
                        Object.entries(currentHierarchy).map(([key, value]) => (
                          <TreeNode
                            key={key}
                            name={key}
                            data={value}
                            level={0}
                            onSelect={setSelectedTerm}
                          />
                        ))
                      ) : (
                        <p className="p-4 text-center text-muted-foreground">Loading terminology...</p>
                      )}
                    </div>
                  </CardContent>
                </Card>
              </div>

              {/* Term Details */}
              <div>
                {selectedTerm ? (
                  <Card className="card-medical-elevated h-[600px]">
                    <CardHeader>
                      <div className="flex items-start justify-between">
                        <div>
                          <CardTitle className="text-xl text-primary mb-1">
                            {selectedTerm.name}
                          </CardTitle>
                          <div className="flex items-center gap-2">
                            <Badge variant="secondary">{selectedTerm.code}</Badge>
                            <Badge variant="outline" className="capitalize">
                              {activeTab}
                            </Badge>
                          </div>
                        </div>
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-6">
                      <div>
                        <h4 className="font-semibold text-foreground mb-3">Definition</h4>
                        <p className="text-muted-foreground leading-relaxed">
                          {selectedTerm.definition}
                        </p>
                      </div>

                      <div>
                        <h4 className="font-semibold text-foreground mb-3">Synonyms</h4>
                        <div className="flex flex-wrap gap-2">
                          {selectedTerm.synonyms?.map((synonym: string, index: number) => (
                            <Badge key={index} variant="outline" className="text-sm">
                              {synonym}
                            </Badge>
                          ))}
                        </div>
                      </div>

                      <div>
                        <h4 className="font-semibold text-foreground mb-3">Classical References</h4>
                        <div className="space-y-2">
                          {selectedTerm.references?.map((ref: string, index: number) => (
                            <div key={index} className="flex items-center gap-2 p-2 bg-muted/30 rounded-md">
                              <FileText className="w-4 h-4 text-primary" />
                              <span className="text-sm text-foreground">{ref}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ) : (
                  <Card className="card-medical h-[600px] flex items-center justify-center">
                    <CardContent className="text-center">
                      <BookOpen className="w-12 h-12 text-muted-foreground mx-auto mb-4" />
                      <h3 className="text-lg font-medium text-foreground mb-2">
                        Select a Term
                      </h3>
                      <p className="text-muted-foreground max-w-sm">
                        Click on any term in the hierarchy to view its detailed information,
                        definitions, and classical references.
                      </p>
                    </CardContent>
                  </Card>
                )}
              </div>
            </div>
          </Tabs>
        </div>
      </div>
    </div>
  )
}