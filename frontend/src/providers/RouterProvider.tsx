import React from "react"
import { RouterProvider as RouterProviderBase } from "react-router-dom"
import { router } from "../routes/router"

export const RouterProvider: React.FC = () => {
  return <RouterProviderBase router={router} />
}
