import { BarChart, Bar, ResponsiveContainer, XAxis, YAxis, Tooltip } from 'recharts'

export default function ReportChart({title, counts}) {
  const data = Object.entries(counts).map(([key, count]) => ({label:key.replaceAll('_',' '), count}))
  return <section className="reports-panel min-w-0">
    <h3 className="font-bold">{title}</h3>
    {data.length ? <ResponsiveContainer width="100%" height={240}>
      <BarChart layout="vertical" data={data} margin={{right:20}}>
        <XAxis type="number" allowDecimals={false}/>
        <YAxis type="category" dataKey="label" width={145} tick={{fontSize:11}} interval={0}/>
        <Tooltip/>
        <Bar dataKey="count" fill="#3478f6" radius={[0,5,5,0]}/>
      </BarChart>
    </ResponsiveContainer> : <p className="empty-report">No data for this report.</p>}
  </section>
}
