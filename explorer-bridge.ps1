$ErrorActionPreference = "Stop"
$projectRoot = $PSScriptRoot
$outputsRoot = [System.IO.Path]::GetFullPath((Join-Path $projectRoot "data\outputs"))
$listener = [System.Net.HttpListener]::new()
$listener.Prefixes.Add("http://localhost:8091/")
$listener.Start()

try {
    while ($listener.IsListening) {
        $context = $listener.GetContext()
        $request = $context.Request
        $response = $context.Response
        $response.Headers.Add("Access-Control-Allow-Origin", "http://localhost:8090")
        if ($request.HttpMethod -eq "OPTIONS") {
            $response.StatusCode = 204
            $response.Close()
            continue
        }
        if ($request.Url.AbsolutePath -eq "/open") {
            $job = $request.QueryString["job"]
            if ($job -match '^[a-f0-9]{12}$') {
                $candidate = [System.IO.Path]::GetFullPath((Join-Path $outputsRoot $job))
                if ($candidate.StartsWith($outputsRoot, [System.StringComparison]::OrdinalIgnoreCase) -and (Test-Path -LiteralPath $candidate -PathType Container)) {
                    Start-Process explorer.exe -ArgumentList @($candidate)
                    $response.StatusCode = 204
                } else {
                    $response.StatusCode = 404
                }
            } else {
                $response.StatusCode = 400
            }
        } else {
            $response.StatusCode = 404
        }
        $response.Close()
    }
} finally {
    $listener.Stop()
    $listener.Close()
}
