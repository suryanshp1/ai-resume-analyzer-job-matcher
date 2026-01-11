import React from 'react';
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Progress } from "@/components/ui/progress";
import { UploadCloud, CheckCircle, AlertCircle, FileText, Briefcase } from "lucide-react";
import { useAnalysisStore } from "@/store/useAnalysisStore";

export const ResumeAnalyzer: React.FC = () => {
    // Global State
    const {
        file, jobDescription, loading, progress, statusMessage, result, error,
        setFile, setJobDescription, setLoading, setProgress, setStatusMessage, setResult, setError, resetAnalysis
    } = useAnalysisStore();

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files[0]) {
            setFile(e.target.files[0]);
        }
    };

    const pollStatus = async (taskId: string) => {
        let progressCounter = 10;
        setProgress(10);
        setStatusMessage("Agents are reviewing your resume...");

        const interval = setInterval(async () => {
            try {
                const res = await fetch(`${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/api/status/${taskId}`);
                if (!res.ok) {
                    clearInterval(interval);
                    setError("Polling failed - Backend unreachable");
                    setLoading(false);
                    return;
                }
                const data = await res.json();

                if (data.status === 'completed') {
                    clearInterval(interval);
                    setProgress(100);
                    setStatusMessage("Analysis complete!");
                    setResult({
                        analysis_summary: data.analysis,
                        advice: data.advice,
                        match_confidence: data.match_confidence
                    });
                    setLoading(false);
                } else if (data.status === 'failed') {
                    clearInterval(interval);
                    setError(data.error || "Analysis failed");
                    setLoading(false);
                    setProgress(0);
                } else {
                    // Processing
                    progressCounter = Math.min(progressCounter + 5, 90);
                    setProgress(progressCounter);
                    if (progressCounter > 30) setStatusMessage("Matching skills...");
                    if (progressCounter > 60) setStatusMessage("Generating advice...");
                }
            } catch (e) {
                console.error("Poll error", e);
                clearInterval(interval);
                setError("Network error during polling");
                setLoading(false);
            }
        }, 2000);
    };

    const handleAnalyze = async () => {
        if (!file) {
            setError("Please upload a resume first.");
            return;
        }

        resetAnalysis();
        setLoading(true);
        setProgress(5);

        const formData = new FormData();
        formData.append('file', file);
        formData.append('job_description', jobDescription);

        try {
            const response = await fetch(`${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/api/analyze`, {
                method: 'POST',
                body: formData,
            });

            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || "Analysis failed");
            }

            const data = await response.json();
            if (data.task_id) {
                pollStatus(data.task_id);
            } else {
                throw new Error("Invalid response from server");
            }

        } catch (err: any) {
            setError(err.message);
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen bg-background p-6 md:p-12 font-sans text-foreground">
            <header className="mb-12 text-center max-w-2xl mx-auto space-y-4">
                <div className="inline-flex items-center justify-center p-3 bg-primary/10 rounded-full mb-4">
                    <Briefcase className="h-8 w-8 text-primary" />
                </div>
                <h1 className="text-4xl md:text-5xl font-bold tracking-tight bg-gradient-to-r from-primary to-blue-600 bg-clip-text text-transparent">
                    AI Resume Architect
                </h1>
                <p className="text-muted-foreground text-lg">
                    Optimize your career trajectory with our Agentic Intelligence Swarm.
                </p>
            </header>

            <main className="max-w-6xl mx-auto grid gap-8 lg:grid-cols-2">
                {/* Input Section */}
                <Card className="h-fit">
                    <CardHeader>
                        <CardTitle>Analysis Setup</CardTitle>
                        <CardDescription>Upload your resume and the target job description.</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-6">
                        {/* File Upload */}
                        <div className="space-y-2">
                            <Label htmlFor="resume">Resume (PDF/DOCX)</Label>
                            <div className="border-2 border-dashed border-muted-foreground/25 rounded-lg p-8 text-center hover:bg-muted/50 transition-colors relative group">
                                <input
                                    type="file"
                                    id="resume"
                                    onChange={handleFileChange}
                                    accept=".pdf,.docx,.txt"
                                    className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                                />
                                <div className="flex flex-col items-center gap-2">
                                    <UploadCloud className="h-10 w-10 text-muted-foreground group-hover:text-primary transition-colors" />
                                    <p className="text-sm font-medium text-muted-foreground">
                                        {file ? <span className="text-primary font-bold">{file.name}</span> : "Drag & drop or Click to upload"}
                                    </p>
                                </div>
                            </div>
                        </div>

                        {/* Job Description */}
                        <div className="space-y-2">
                            <Label htmlFor="job">Job Description</Label>
                            <Textarea
                                id="job"
                                value={jobDescription}
                                onChange={(e) => setJobDescription(e.target.value)}
                                placeholder="Paste the full job description here..."
                                className="min-h-[200px]"
                            />
                        </div>

                        {error && (
                            <div className="p-3 bg-destructive/10 text-destructive rounded-md flex items-center gap-2 text-sm">
                                <AlertCircle className="h-4 w-4" /> {error}
                            </div>
                        )}
                    </CardContent>
                    <CardFooter>
                        <Button
                            className="w-full"
                            size="lg"
                            onClick={handleAnalyze}
                            disabled={loading}
                            variant="default" // "premium" could be used if defined
                        >
                            {loading ? "Agents Collaborating..." : "Analyze Match"}
                        </Button>
                    </CardFooter>
                </Card>

                {/* Results Section */}
                <div className="space-y-6">
                    {loading && (
                        <Card>
                            <CardHeader>
                                <CardTitle>Analysis in Progress</CardTitle>
                                <CardDescription>{statusMessage}</CardDescription>
                            </CardHeader>
                            <CardContent className="space-y-4">
                                <Progress value={progress} className="h-2" />
                                <div className="grid grid-cols-3 gap-4 text-center text-xs text-muted-foreground">
                                    <div className={progress > 10 ? "text-primary font-medium" : ""}>Parsing</div>
                                    <div className={progress > 40 ? "text-primary font-medium" : ""}>Matching</div>
                                    <div className={progress > 80 ? "text-primary font-medium" : ""}>Advising</div>
                                </div>
                            </CardContent>
                        </Card>
                    )}

                    {!loading && !result && (
                        <Card className="h-full flex items-center justify-center min-h-[400px] border-dashed bg-muted/20">
                            <div className="text-center space-y-4 p-6">
                                <div className="p-4 bg-background rounded-full inline-block shadow-sm">
                                    <FileText className="h-8 w-8 text-muted-foreground" />
                                </div>
                                <h3 className="font-semibold text-lg">Detailed Analysis await</h3>
                                <p className="text-sm text-muted-foreground max-w-xs mx-auto">
                                    Your results including match score, executive summary, and actionable advice will appear here.
                                </p>
                            </div>
                        </Card>
                    )}

                    {result && !loading && (
                        <div className="space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">

                            {/* Match Score Card */}
                            <Card className="overflow-hidden border-primary/20">
                                <div className="bg-primary/5 p-6 flex items-center justify-between">
                                    <div>
                                        <CardTitle className="text-xl">Match Confidence</CardTitle>
                                        <CardDescription>Based on semantic similarity</CardDescription>
                                    </div>
                                    <div className="flex items-center gap-2">
                                        <span className="text-5xl font-bold tracking-tighter text-primary">
                                            {Math.round(result.match_confidence * 100)}%
                                        </span>
                                    </div>
                                </div>
                            </Card>

                            <Card>
                                <CardHeader>
                                    <CardTitle className="flex items-center gap-2">
                                        <FileText className="h-5 w-5 text-primary" />
                                        Executive Summary
                                    </CardTitle>
                                </CardHeader>
                                <CardContent>
                                    <p className="leading-relaxed text-muted-foreground">
                                        {result.analysis_summary}
                                    </p>
                                </CardContent>
                            </Card>

                            <Card>
                                <CardHeader>
                                    <CardTitle className="flex items-center gap-2">
                                        <CheckCircle className="h-5 w-5 text-green-600" />
                                        Strategic Advice
                                    </CardTitle>
                                </CardHeader>
                                <CardContent>
                                    <ul className="space-y-4">
                                        {result.advice.map((item, index) => (
                                            <li key={index} className="flex flex-col gap-2 text-sm bg-muted/50 p-4 rounded-md">
                                                <div className="flex items-start gap-3">
                                                    <div className="h-2 w-2 mt-1.5 rounded-full bg-primary shrink-0" />
                                                    <div className="flex-1">
                                                        <div className="font-semibold text-foreground mb-1">{item.step}</div>
                                                        <div className="text-muted-foreground">{item.action}</div>
                                                    </div>
                                                </div>
                                            </li>
                                        ))}
                                    </ul>
                                </CardContent>
                            </Card>
                        </div>
                    )}
                </div>
            </main>
        </div>
    );
};
