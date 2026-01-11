import React, { useState } from 'react';
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { UploadCloud, Search, Briefcase, PlusCircle, Check } from "lucide-react";

interface JobMatchResult {
    job_id: string;
    score: number;
    reasoning: string;
}

export const JobMatcher: React.FC = () => {
    // Search State
    const [file, setFile] = useState<File | null>(null);
    const [matches, setMatches] = useState<JobMatchResult[]>([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    // Admin State (Add Job)
    const [jobTitle, setJobTitle] = useState("");
    const [jobDesc, setJobDesc] = useState("");
    const [addJobStatus, setAddJobStatus] = useState<string | null>(null);

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files[0]) {
            setFile(e.target.files[0]);
        }
    };

    const handleMatch = async () => {
        if (!file) {
            setError("Please upload a resume first.");
            return;
        }
        setLoading(true);
        setError(null);
        setMatches([]);

        const formData = new FormData();
        formData.append('file', file);
        formData.append('limit', '5');

        try {
            const res = await fetch(`${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/api/match`, {
                method: 'POST',
                body: formData,
            });

            if (!res.ok) {
                const errData = await res.json();
                throw new Error(errData.detail || "Matching failed");
            }

            const data = await res.json();
            setMatches(data.matches);
        } catch (e: any) {
            console.error(e);
            setError(e.message);
        } finally {
            setLoading(false);
        }
    };

    const handleAddJob = async () => {
        if (!jobTitle || !jobDesc) return;
        setAddJobStatus("Adding...");

        try {
            const res = await fetch(`${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/api/jobs`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ title: jobTitle, description: jobDesc })
            });

            if (res.ok) {
                setAddJobStatus("Job Added!");
                setJobTitle("");
                setJobDesc("");
                setTimeout(() => setAddJobStatus(null), 3000);
            } else {
                setAddJobStatus("Failed to add job");
            }
        } catch (e) {
            setAddJobStatus("Error adding job");
        }
    };

    return (
        <div className="min-h-screen bg-background p-6 md:p-12 font-sans text-foreground">
            <header className="mb-12 text-center max-w-2xl mx-auto space-y-4">
                <div className="inline-flex items-center justify-center p-3 bg-purple-500/10 rounded-full mb-4">
                    <Search className="h-8 w-8 text-purple-600" />
                </div>
                <h1 className="text-4xl md:text-5xl font-bold tracking-tight bg-gradient-to-r from-purple-600 to-pink-600 bg-clip-text text-transparent">
                    Smart Job Matcher
                </h1>
                <p className="text-muted-foreground text-lg">
                    Find the perfect role using vector semantic search.
                </p>
            </header>

            <main className="max-w-6xl mx-auto grid gap-8 lg:grid-cols-2">

                {/* Find Matches Column */}
                <div className="space-y-8">
                    <Card className="h-fit border-purple-200">
                        <CardHeader>
                            <CardTitle>Find Matches</CardTitle>
                            <CardDescription>Upload your resume to find the best matching jobs.</CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-6">
                            <div className="space-y-2">
                                <Label htmlFor="resume-match">Resume (PDF/DOCX)</Label>
                                <div className="border-2 border-dashed border-purple-100 rounded-lg p-8 text-center hover:bg-purple-50/50 transition-colors relative group">
                                    <input
                                        type="file"
                                        id="resume-match"
                                        onChange={handleFileChange}
                                        accept=".pdf,.docx,.txt"
                                        className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                                    />
                                    <div className="flex flex-col items-center gap-2">
                                        <UploadCloud className="h-10 w-10 text-muted-foreground group-hover:text-purple-600 transition-colors" />
                                        <p className="text-sm font-medium text-muted-foreground">
                                            {file ? <span className="text-purple-600 font-bold">{file.name}</span> : "Drag & drop or Click to upload"}
                                        </p>
                                    </div>
                                </div>
                            </div>

                            {error && <div className="text-destructive text-sm bg-destructive/10 p-2 rounded">{error}</div>}

                            <Button
                                className="w-full bg-purple-600 hover:bg-purple-700"
                                size="lg"
                                onClick={handleMatch}
                                disabled={loading}
                            >
                                {loading ? "Searching Database..." : "Find Matching Jobs"}
                            </Button>
                        </CardContent>
                    </Card>

                    {/* Results List */}
                    <div className="space-y-4">
                        {matches.length > 0 && <h3 className="text-xl font-semibold">Match Results</h3>}
                        {matches.map((job) => (
                            <Card key={job.job_id} className="overflow-hidden hover:shadow-md transition-shadow">
                                <div className="flex items-center">
                                    <div className="w-24 bg-purple-100 flex flex-col items-center justify-center p-4 h-full min-h-[100px]">
                                        <span className="text-2xl font-bold text-purple-700">{Math.round(job.score * 100)}%</span>
                                        <span className="text-xs text-purple-600 font-medium">MATCH</span>
                                    </div>
                                    <div className="p-4 flex-1">
                                        <h4 className="font-semibold text-lg mb-1">{job.reasoning.replace("Match with ", "")}</h4>
                                        <p className="text-sm text-muted-foreground line-clamp-2">Job ID: {job.job_id}</p>
                                    </div>
                                </div>
                            </Card>
                        ))}
                        {matches.length === 0 && !loading && !error && (
                            <div className="text-center p-8 text-muted-foreground/50 border-2 border-dashed rounded-lg">
                                No matches found yet.
                            </div>
                        )}
                    </div>
                </div>

                {/* Admin / Add Job Column */}
                <div>
                    <Card className="h-fit">
                        <CardHeader>
                            <CardTitle className="flex items-center gap-2">
                                <PlusCircle className="h-5 w-5" />
                                Post a Job (Demo)
                            </CardTitle>
                            <CardDescription>Add a job to the database to test the matching.</CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-4">
                            <div className="space-y-2">
                                <Label>Job Title</Label>
                                <Input
                                    placeholder="e.g. Senior Python Developer"
                                    value={jobTitle}
                                    onChange={(e) => setJobTitle(e.target.value)}
                                />
                            </div>
                            <div className="space-y-2">
                                <Label>Job Description</Label>
                                <Textarea
                                    placeholder="Paste job requirements here..."
                                    className="min-h-[150px]"
                                    value={jobDesc}
                                    onChange={(e) => setJobDesc(e.target.value)}
                                />
                            </div>
                        </CardContent>
                        <CardFooter>
                            <Button variant="outline" onClick={handleAddJob} disabled={!jobTitle || !jobDesc}>
                                {addJobStatus === "Adding..." ? "Adding..." : "Add Job to Database"}
                            </Button>
                            {addJobStatus && addJobStatus !== "Adding..." && (
                                <span className="ml-4 flex items-center gap-1 text-green-600 font-medium text-sm animate-in fade-in">
                                    <Check className="h-4 w-4" /> {addJobStatus}
                                </span>
                            )}
                        </CardFooter>
                    </Card>
                </div>

            </main>
        </div>
    );
};
