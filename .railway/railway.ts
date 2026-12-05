import { defineRailway, github, project, service, volume } from "railway/iac";
// This repository manages only its own resources in the environment. Other
// repositories export their own partial name.
// See https://docs.railway.com/infrastructure-as-code#multi-repo-projects
export const partial = "Master-Data-Science-IA";
export default defineRailway(() => {
  // Volumen ya existente con los datos del colector (montado en /data, DATA_DIR=/data).
  // Declararlo aquí evita que IaC lo dé por sobrante.
  const datos = volume("master-data-science-ia-volume", { region: "sfo", sizeMB: 5000 });

  const MasterDataScienceIA = service("Master-Data-Science-IA", {
    source: github("Sergiobit96/Master-Data-Science-IA", { branch: "feature/colector-gtfsrt", checkSuites: false }),
    build: { buildEnvironment: "V3", builder: "RAILPACK" },
    start: "python -m src.ingesta.colector_gtfsrt",
    replicas: { "sfo": 1 },
    // Como en el railway.json: si el colector se para, Railway lo vuelve a arrancar
    deploy: { restartPolicyType: "ALWAYS" },
    volumeMounts: { "/data": datos },
    networking: { privateNetworkEndpoint: "master-data-science-ia" },
  });

  return project("merry-unity", {
    variables: { managed: false },
    resources: [MasterDataScienceIA, datos],
  });
});
