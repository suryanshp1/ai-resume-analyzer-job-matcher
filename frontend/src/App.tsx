import { useState } from 'react'
import { ResumeAnalyzer } from './components/ResumeAnalyzer'
import { JobMatcher } from './components/JobMatcher'
import { Button } from "@/components/ui/button"

function App() {
  const [activeTab, setActiveTab] = useState<'analyzer' | 'matcher'>('analyzer');

  return (
    <div className="relative">
      <div className="absolute top-4 right-4 z-50 flex gap-2 bg-background/80 p-1 rounded-lg backdrop-blur sticky">
        <Button
          variant={activeTab === 'analyzer' ? 'default' : 'ghost'}
          onClick={() => setActiveTab('analyzer')}
          size="sm"
        >
          Resume Analyzer
        </Button>
        <Button
          variant={activeTab === 'matcher' ? 'default' : 'ghost'}
          onClick={() => setActiveTab('matcher')}
          size="sm"
        >
          Job Matcher
        </Button>
      </div>

      {activeTab === 'analyzer' ? <ResumeAnalyzer /> : <JobMatcher />}
    </div>
  )
}

export default App
