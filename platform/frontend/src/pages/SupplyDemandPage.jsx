import AppHeader from '../components/AppHeader'

export default function SupplyDemandPage() {
  return (
    <div className="h-screen flex flex-col">
      <AppHeader />
      <iframe
        src="/supply-demand/Employee_Demand_Dashboard.html"
        title="Talent Pool Planner"
        className="flex-1 min-h-0 w-full border-0"
      />
    </div>
  )
}
