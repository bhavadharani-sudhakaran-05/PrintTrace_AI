import React from 'react';
import HeroBanner from '../components/HeroBanner';
import UploadCard from '../components/UploadCard';
import AnalysisResultCard from '../components/AnalysisResultCard';
import ProductionDetailsCard from '../components/ProductionDetailsCard';
import QualityChartCard from '../components/QualityChartCard';
import HistoricalInsightsCard from '../components/HistoricalInsightsCard';
import RecentActivityCard from '../components/RecentActivityCard';

export default function DashboardPage({
  dashboardData,
  isAnalyzing,
  onAnalyzeFile,
  onAnalyzeSample,
  onViewDetails,
  onNavigate
}) {
  const { kpis, latestInspection, weeklyTrend, recentActivity } = dashboardData || {};

  return (
    <div className="space-y-5">
      <HeroBanner />

      {/* Row 1: Upload Fabric Image (4 cols) + Analysis Results (8 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
        <div className="lg:col-span-4 flex">
          <div className="w-full">
            <UploadCard
              onAnalyzeFile={onAnalyzeFile}
              onAnalyzeSample={onAnalyzeSample}
              isAnalyzing={isAnalyzing}
            />
          </div>
        </div>
        <div className="lg:col-span-8 flex">
          <div className="w-full">
            <AnalysisResultCard
              inspection={latestInspection}
              onViewDetails={onViewDetails}
            />
          </div>
        </div>
      </div>

      {/* Row 2: Production Details (4 cols) + Quality Dashboard Chart (4 cols) + Historical Insights & Recent Activity (4 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
        <div className="lg:col-span-4 flex">
          <div className="w-full">
            <ProductionDetailsCard
              inspection={latestInspection}
              onViewDetails={onViewDetails}
            />
          </div>
        </div>

        <div className="lg:col-span-4 flex">
          <div className="w-full">
            <QualityChartCard weeklyTrend={weeklyTrend} />
          </div>
        </div>

        <div className="lg:col-span-4 flex flex-col gap-5">
          <HistoricalInsightsCard kpis={kpis} />
          <RecentActivityCard
            activities={recentActivity}
            onViewAll={() => onNavigate('history')}
          />
        </div>
      </div>
    </div>
  );
}
