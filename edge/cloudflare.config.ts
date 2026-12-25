import { bindings, defineConfig } from "cf/config";

// rakib.srown.com: serves the built site and passes server paths to the Django server.
// Secret EDGE_KEY: the same value as in the server's .env
export default defineConfig({
	worker: {
		name: "rakib-portfolio",
		compatibilityDate: "2026-12-01",
		entrypoint: "worker.js",
		workersDev: false,
		assets: {
			runWorkerFirst: [
				"/api/*",
				"/panel",
				"/panel/*",
				"/enter/*",
				"/account/*",
				"/static/*",
				"/media/*",
				"/get/*",
				"/Rakib_Hassan_CV.pdf",
				"/Rakib_Hassan_Resume.pdf",
			],
		},
		domains: [
			"rakib.srown.com",
		],
		env: {
			ORIGIN: bindings.text("https://8000-agrhk6hg4654qxofl46vurpafu.instabox.tech"),
			ASSETS: bindings.assets(),
		},
	},
});
