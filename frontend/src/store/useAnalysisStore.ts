import { create } from 'zustand'

interface AdviceItem {
    step: string
    action: string
}

interface AnalysisResult {
    analysis_summary: string
    advice: AdviceItem[]
    match_confidence: number
}

interface AnalysisState {
    // State
    file: File | null
    jobDescription: string
    loading: boolean
    progress: number
    statusMessage: string
    result: AnalysisResult | null
    error: string | null

    // Actions
    setFile: (file: File | null) => void
    setJobDescription: (desc: string) => void
    setLoading: (loading: boolean) => void
    setProgress: (progress: number) => void
    setStatusMessage: (msg: string) => void
    setResult: (result: AnalysisResult | null) => void
    setError: (error: string | null) => void
    resetAnalysis: () => void
}

export const useAnalysisStore = create<AnalysisState>((set) => ({
    file: null,
    jobDescription: "Software Engineer",
    loading: false,
    progress: 0,
    statusMessage: "Ready",
    result: null,
    error: null,

    setFile: (file) => set({ file }),
    setJobDescription: (jobDescription) => set({ jobDescription }),
    setLoading: (loading) => set({ loading }),
    setProgress: (progress) => set({ progress }),
    setStatusMessage: (statusMessage) => set({ statusMessage }),
    setResult: (result) => set({ result }),
    setError: (error) => set({ error }),
    resetAnalysis: () => set({
        loading: false,
        progress: 0,
        statusMessage: "Ready",
        result: null,
        error: null
    }),
}))
