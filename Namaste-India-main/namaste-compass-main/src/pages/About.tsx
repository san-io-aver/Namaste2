import { BookOpen, Users, Target, Award, Github, Mail, Globe } from "lucide-react";
import { Header } from "@/components/Layout/Header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

const teamMembers = [
  {
    name: "Raghav Kaushik",
    role: "Project Lead & Full-Stack Developer",
    bio: "Leading the development and architecture of the NAMASTE platform, focusing on bridging traditional and modern medical informatics.",
    image: "👨‍💻"
  },
  {
    name: "Bhavik Malik",
    role: "Backend & API Specialist",
    bio: "Develops the robust server-side logic and API that powers the terminology mapping and data processing.",
    image: "👨‍💻"
  },
  {
    name: "Deeptimoy Padhy",
    role: "Machine Learning Engineer",
    bio: "Specializes in natural language processing and semantic search to improve the accuracy of terminology mapping.",
    image: "👨‍💻"
  },
  {
    name: "Annanya Gera",
    role: "Frontend & UI/UX Developer",
    bio: "Designs and builds the intuitive user interface, ensuring a seamless experience for clinicians and researchers.",
    image: "👩‍💻"
  },
  {
    name: "Saniyo Sreekanth",
    role: "Data & Terminology Specialist",
    bio: "Manages and preprocesses the traditional medicine terminology data, ensuring its quality and integrity.",
    image: "👨‍💻"
  },
  {
    name: "Yashvardhan Singh",
    role: "FHIR & Interoperability Expert",
    bio: "Focuses on ensuring the platform's compliance with global healthcare standards like FHIR and ICD-11.",
    image: "👨‍💻"
  }
];

export default function About() {
  const openLink = (url: string) => {
    window.open(url, "_blank", "noopener,noreferrer");
  };

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <div className="pt-16">
        <div className="container mx-auto px-4 py-8">
          {/* Hero Section */}
          <div className="text-center mb-12">
            <div className="w-16 h-16 bg-primary rounded-2xl flex items-center justify-center mx-auto mb-4">
              <span className="text-primary-foreground font-bold text-2xl">न</span>
            </div>
            <h1 className="text-4xl font-bold text-foreground mb-4">
              About NAMASTE X ICD
            </h1>
            <p className="text-xl text-muted-foreground max-w-3xl mx-auto leading-relaxed">
              Bridging traditional Indian medicine with modern healthcare standards through 
              precise terminology mapping and international classification integration.
            </p>
          </div>

          {/* Mission & Vision */}
          <div className="grid md:grid-cols-3 gap-8 mb-12">
            <Card className="card-medical-elevated text-center">
              <CardHeader>
                <Target className="w-12 h-12 text-primary mx-auto mb-2" />
                <CardTitle>Mission</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-muted-foreground">
                  To create accurate, clinically validated mappings between traditional 
                  Indian medicine terminologies and international healthcare standards.
                </p>
              </CardContent>
            </Card>

            <Card className="card-medical-elevated text-center">
              <CardHeader>
                <Globe className="w-12 h-12 text-primary mx-auto mb-2" />
                <CardTitle>Vision</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-muted-foreground">
                  A globally recognized platform that seamlessly integrates traditional 
                  medicine knowledge with modern healthcare informatics.
                </p>
              </CardContent>
            </Card>

            <Card className="card-medical-elevated text-center">
              <CardHeader>
                <Award className="w-12 h-12 text-primary mx-auto mb-2" />
                <CardTitle>Impact</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-muted-foreground">
                  Enabling interoperability between traditional and modern healthcare 
                  systems for better patient outcomes worldwide.
                </p>
              </CardContent>
            </Card>
          </div>

          {/* What is NAMASTE */}
          <Card className="card-medical mb-12">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <BookOpen className="w-6 h-6" />
                What is NAMASTE X ICD?
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-muted-foreground leading-relaxed">
                <strong className="text-foreground">NAMASTE X ICD</strong> (Network for Ayurveda, Medicine, Alternative, 
                Siddha, Traditional, and Emerging healthcare) is a comprehensive initiative to standardize 
                and map traditional Indian medicine terminologies to international healthcare classifications.
              </p>
              
              <div className="grid md:grid-cols-3 gap-6 mt-6">
                <div>
                  <h4 className="font-semibold text-foreground mb-2">Traditional Systems Covered</h4>
                  <div className="space-y-2">
                    <Badge variant="outline">Ayurveda</Badge>
                    <Badge variant="outline">Siddha</Badge>
                    <Badge variant="outline">Unani</Badge>
                  </div>
                </div>
                <div>
                  <h4 className="font-semibold text-foreground mb-2">International Standards</h4>
                  <div className="space-y-2">
                    <Badge variant="outline">ICD-11</Badge>
                    <Badge variant="outline">SNOMED CT</Badge>
                    <Badge variant="outline">FHIR R4</Badge>
                  </div>
                </div>
                <div>
                  <h4 className="font-semibold text-foreground mb-2">Key Features</h4>
                  <div className="space-y-2">
                    <Badge variant="outline">Expert Validation</Badge>
                    <Badge variant="outline">AI-Assisted Mapping</Badge>
                    <Badge variant="outline">Semantic Analysis</Badge>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Team Section */}
          <div className="mb-12">
            <h2 className="text-3xl font-bold text-foreground mb-8 text-center">Our Expert Team</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-6">
              {teamMembers.map((member, index) => (
                <Card key={index} className="card-medical text-center">
                  <CardHeader>
                    <div className="text-4xl mb-2">{member.image}</div>
                    <CardTitle className="text-lg">{member.name}</CardTitle>
                    <CardDescription className="font-medium text-primary">
                      {member.role}
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm text-muted-foreground leading-relaxed">
                      {member.bio}
                    </p>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>

          {/* Contact & Collaboration */}
          <div className="grid md:grid-cols-2 gap-8">
            <Card className="card-medical">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Users className="w-5 h-5" />
                  Collaboration
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-muted-foreground">
                  We welcome collaboration with traditional medicine institutions, 
                  healthcare organizations, and technology partners.
                </p>
                <div className="space-y-2">
                  <p className="text-sm font-medium text-foreground">Partner Organizations:</p>
                  <div className="text-sm text-muted-foreground space-y-1">
                    <div>• All India Institute of Ayurveda</div>
                    <div>• National Institute of Siddha</div>
                    <div>• Central Council for Research in Unani Medicine</div>
                    <div>• WHO Traditional Medicine Programme</div>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card className="card-medical">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Mail className="w-5 h-5" />
                  Get in Touch
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-muted-foreground">
                  For research collaborations, technical support, or general inquiries 
                  about the NAMASTE X ICD platform.
                </p>
                <div className="space-y-3">
                  <Button variant="outline" className="w-full justify-start" onClick={() => openLink("mailto:raghavv.kaushik@gmail.com")}>
                    <Mail className="w-4 h-4 mr-2" />
                    raghavv.kaushik@gmail.com
                  </Button>
                  <Button variant="outline" className="w-full justify-start" onClick={() => openLink("https://github.com/Raghav-gpu/Namaste-India")}>
                    <Github className="w-4 h-4 mr-2" />
                    github.com/Raghav-gpu/Namaste-India
                  </Button>
                  <Button variant="outline" className="w-full justify-start" onClick={() => openLink("http://www.namaste-portal.org")} disabled>
                    <Globe className="w-4 h-4 mr-2" />
                    www.namaste-portal.org (coming soon)
                  </Button>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
}