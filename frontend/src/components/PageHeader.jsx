export default function PageHeader({ title, description, actions }) {
  return (
    <div className="mb-6 flex flex-wrap ringan:border-b ringan:border-slate-200 ringan:pb-5 items-end justify-between gap-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-900 sm:text-2xl ringan:sm:text-3xl">
          {title}
        </h1>
        {description && <p className="mt-1 text-sm text-slate-500">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}
