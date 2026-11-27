import React, { useState, useEffect } from 'react';
import { useWorkspace } from '../contexts/WorkspaceContext';
import { forecastApi } from '../api/forecast';
import { formatMoney } from '../utils/format';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { LoadingSpinner } from '../components/ui/LoadingSpinner';
import { ErrorState } from '../components/ui/ErrorState';
import { EmptyState } from '../components/ui/EmptyState';
import { StatusBadge } from '../components/ui/StatusBadge';
import { ForecastChart } from '../components/charts/ForecastChart';
import { TrendingUp, RefreshCw, BarChart2 } from 'lucide-react';

export function ForecastPage() {
  const { currentWorkspace, currency: currencyFromContext, isLoading: wsLoading, formatConverted, fxRate, convertWithFx } = useWorkspace();
  const [forecast, setForecast] = useState<any>(null);
  const [horizonDays, setHorizonDays] = useState<number>(30);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);

  const loadForecast = async (days: number = horizonDays) => {
    if (!currentWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const data = await forecastApi.get(currentWorkspace.id, days);
      setForecast(data);
    } catch (err: any) {
      if (err.response?.status === 404) {
        setForecast(null);
      } else {
        setError(err.message || 'Failed to load forecast');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (currentWorkspace) {
      loadForecast(horizonDays);
    } else if (!wsLoading) {
      setLoading(false);
    }
  }, [currentWorkspace, wsLoading, horizonDays]);

  const generateForecast = async () => {
    if (!currentWorkspace) return;
    setGenerating(true);
    setError(null);
    try {
      const data = await forecastApi.generate(currentWorkspace.id, horizonDays);
      setForecast(data);
    } catch (err: any) {
      setError(err.message || 'Failed to generate forecast');
    } finally {
      setGenerating(false);
    }
  };

  if (loading || wsLoading) return <LoadingSpinner />;
  if (error) return <ErrorState message={error} onRetry={() => loadForecast(horizonDays)} />;

  const currency = currencyFromContext || 'USD';
  const rawDaily = forecast?.daily_forecast || forecast?.daily_forecasts || [];
  const rawHist = forecast?.historical_cash || [];
  const summary = forecast?.summary || {};
  const metrics = forecast?.metrics || {};
  const modelInfo = forecast?.model_info || {};

  const chartMultiplier = (convertWithFx && currency.toUpperCase() === 'INR')
    ? fxRate
    : 1;

  const histData = rawHist.map((h: any) => ({
    date: h.date,
    actual: Math.round((h.actual ?? h.cash_position_minor ?? 0) * chartMultiplier),
    income_minor: Math.round((h.income_minor || 0) * chartMultiplier),
    expenses_minor: Math.round((h.expenses_minor || 0) * chartMultiplier),
  }));

  const futureData = rawDaily.map((d: any) => ({
    date: d.date,
    cash_position_minor: Math.round((d.cash_position_minor !== undefined ? d.cash_position_minor : (d.predicted_minor || 0)) * chartMultiplier),
    predicted_minor: Math.round((d.predicted_minor || 0) * chartMultiplier),
    lower_minor: Math.round((d.lower_minor || 0) * chartMultiplier),
    upper_minor: Math.round((d.upper_minor || 0) * chartMultiplier),
    income_minor: Math.round((d.income_minor || 0) * chartMultiplier),
    expenses_minor: Math.round((d.expenses_minor || 0) * chartMultiplier),
  }));

  const combinedData = [...histData, ...futureData];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-stone-900 font-serif">Cash Flow Forecast</h1>
            {forecast?.forecast_type && (
              <StatusBadge status={forecast.forecast_type}>
                {forecast.forecast_type.toUpperCase()} MODEL
              </StatusBadge>
            )}
          </div>
          <p className="text-sm text-stone-500 mt-1">
            Chronologically validated statistical forecasting with day-of-week seasonality, upcoming obligations & uncertainty envelope.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* Horizon Selector */}
          <div className="flex items-center bg-stone-100 p-1 rounded-lg border border-stone-200">
            {[14, 30, 60, 90].map((days) => (
              <button
                key={days}
                onClick={() => setHorizonDays(days)}
                disabled={generating}
                className={`px-2.5 py-1 text-xs font-semibold rounded-md transition-colors ${
                  horizonDays === days
                    ? 'bg-white text-teal-800 shadow-xs'
                    : 'text-stone-600 hover:text-stone-900'
                }`}
              >
                {days}d
              </button>
            ))}
          </div>

          <Button onClick={generateForecast} disabled={generating} className="flex items-center gap-2">
            <RefreshCw className={`w-4 h-4 ${generating ? 'animate-spin' : ''}`} />
            {generating ? 'Recomputing...' : 'Generate Forecast'}
          </Button>
        </div>
      </div>

      {!forecast || combinedData.length === 0 ? (
        <EmptyState
          icon={TrendingUp}
          title="No Forecast Available"
          description="Generate a forecast to predict future cash flows using Exponential Smoothing, Holt-Winters & moving averages."
          actionLabel="Generate Now"
          onAction={generateForecast}
        />
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <Card className="p-5">
              <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wider">Current Cash</h3>
              <p className="mt-2 text-2xl font-bold text-stone-900">
                {formatConverted(forecast.current_balance || summary.current_cash_minor || 0)}
              </p>
            </Card>
            <Card className="p-5">
              <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wider">Projected {horizonDays}-Day Ending</h3>
              <p className="mt-2 text-2xl font-bold text-teal-700">
                {formatConverted(forecast.projected_balance_30d || summary.end_cash_position_minor || 0)}
              </p>
            </Card>
            <Card className="p-5">
              <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wider">Lowest Expected Point</h3>
              <p className="mt-2 text-2xl font-bold text-rose-600">
                {formatConverted(forecast.lowest_balance_30d || summary.lowest_cash_position_minor || 0)}
              </p>
            </Card>
            <Card className="p-5">
              <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wider">Validation Error (MAE)</h3>
              <p className="mt-2 text-2xl font-bold text-stone-700">
                {metrics.mae ? formatConverted(Math.round(metrics.mae * 100)) : 'Validating'}
              </p>
              {metrics.rmse && (
                <span className="text-xs text-stone-400">RMSE: {formatConverted(Math.round(metrics.rmse * 100))}</span>
              )}
            </Card>
          </div>

          <Card className="p-6" title="Cash Position Trajectory & Uncertainty Envelope">
            <div className="h-[360px] mt-2">
              <ForecastChart data={combinedData} currency={currency} />
            </div>

            {/* Model Details and Backtest Comparisons */}
            <div className="mt-4 border-t border-stone-100 pt-3 space-y-2">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between text-xs text-stone-600 gap-2">
                <span>
                  <strong>Algorithm:</strong> {modelInfo.method_label || modelInfo.method || 'Exponential Smoothing / Holt-Winters'}
                </span>
                {modelInfo.model_comparison?.backtest_method && (
                  <span className="text-stone-400 font-mono text-[11px]">
                    Backtest: {modelInfo.model_comparison.backtest_method} ({modelInfo.model_comparison.backtest_days}d test)
                  </span>
                )}
              </div>
              {modelInfo.description && (
                <p className="text-xs text-stone-500">
                  {modelInfo.description}
                </p>
              )}
            </div>
          </Card>
        </>
      )}
    </div>
  );
}

export default ForecastPage;
