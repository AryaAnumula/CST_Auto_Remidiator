import { lazy, Suspense } from "react"
import { createBrowserRouter } from "react-router-dom"
import { Layout } from "../components/layout/Layout"
import { Loader2 } from "lucide-react"

const LoadingFallback = () => (
  <div className="flex-1 flex items-center justify-center min-h-[300px]">
    <Loader2 className="h-8 w-8 text-emerald-500 animate-spin" />
  </div>
)

const Dashboard = lazy(() => import("../pages/Dashboard").then((m) => ({ default: m.Dashboard })))
const Analyze = lazy(() => import("../pages/Analyze").then((m) => ({ default: m.Analyze })))
const Remediate = lazy(() => import("../pages/Remediate").then((m) => ({ default: m.Remediate })))
const Pipeline = lazy(() => import("../pages/Pipeline").then((m) => ({ default: m.Pipeline })))
const Certification = lazy(() => import("../pages/Certification").then((m) => ({ default: m.Certification })))
const Reports = lazy(() => import("../pages/Reports").then((m) => ({ default: m.Reports })))
const Docs = lazy(() => import("../pages/Docs").then((m) => ({ default: m.Docs })))
const Settings = lazy(() => import("../pages/Settings").then((m) => ({ default: m.Settings })))

export const router = createBrowserRouter([
  {
    path: "/",
    element: <Layout />,
    children: [
      {
        index: true,
        element: (
          <Suspense fallback={<LoadingFallback />}>
            <Dashboard />
          </Suspense>
        ),
      },
      {
        path: "analyze",
        element: (
          <Suspense fallback={<LoadingFallback />}>
            <Analyze />
          </Suspense>
        ),
      },
      {
        path: "remediate",
        element: (
          <Suspense fallback={<LoadingFallback />}>
            <Remediate />
          </Suspense>
        ),
      },
      {
        path: "pipeline",
        element: (
          <Suspense fallback={<LoadingFallback />}>
            <Pipeline />
          </Suspense>
        ),
      },
      {
        path: "certification",
        element: (
          <Suspense fallback={<LoadingFallback />}>
            <Certification />
          </Suspense>
        ),
      },
      {
        path: "reports",
        element: (
          <Suspense fallback={<LoadingFallback />}>
            <Reports />
          </Suspense>
        ),
      },
      {
        path: "docs",
        element: (
          <Suspense fallback={<LoadingFallback />}>
            <Docs />
          </Suspense>
        ),
      },
      {
        path: "settings",
        element: (
          <Suspense fallback={<LoadingFallback />}>
            <Settings />
          </Suspense>
        ),
      },
    ],
  },
])
