import { defineRailway, github, postgres, project, redis, service, volume } from "railway/iac";

export default defineRailway(() => {
  const Postgres = postgres("Postgres", { region: "sfo", volume: { alerts: { usage: { "100": {}, "80": {}, "95": {} } }, allowOnlineResize: true, region: "sfo", sizeMB: 500 } });
  Postgres.deploy = { multiRegionConfig: { sfo: { numReplicas: 1 } } };
  Postgres.networking = { privateNetworkEndpoint: "postgres" };
  const Redis = redis("Redis", { region: "sfo", volume: { alerts: { usage: { "100": {}, "80": {}, "95": {} } }, allowOnlineResize: true, region: "sfo", sizeMB: 500 } });
  Redis.deploy = { multiRegionConfig: { sfo: { numReplicas: 1 } }, startCommand: "/bin/sh -c \"rm -rf $RAILWAY_VOLUME_MOUNT_PATH/lost+found/ && exec docker-entrypoint.sh redis-server --requirepass $REDIS_PASSWORD --save 60 1 --dir $RAILWAY_VOLUME_MOUNT_PATH\"" };
  Redis.networking = { privateNetworkEndpoint: "redis" };
  const backendVolume = volume("backend-volume", { alerts: { usage: { "100": {}, "80": {}, "95": {} } }, allowOnlineResize: true, region: "sfo", sizeMB: 500 });
  const backend = service("backend", {
    source: github("mindscope-world/RapidFinil", { branch: "main", checkSuites: false, rootDirectory: "." }),
    build: { buildEnvironment: "V3", builder: "DOCKERFILE", dockerfilePath: "Dockerfile" },
    preDeploy: "alembic upgrade head",
    replicas: { "sfo": 1 },
    domains: [{ domain: "rapidfinil.site", port: 8000 }],
    volumeMounts: { "/data/uploads": backendVolume },
  });
  const ProjectRF = service("ProjectRF", {
    source: github("mindscope-world/RapidFinil", { branch: "main", checkSuites: false }),
    build: { buildEnvironment: "V3", builder: "RAILPACK" },
    replicas: { "sfo": 1 },
    networking: { privateNetworkEndpoint: "projectrf" },
    cdn: { enabled: true },
  });

  return project("eloquent-inspiration", {
    variables: { managed: false },
    resources: [Postgres, backend, ProjectRF, Redis, backendVolume],
  });
});
