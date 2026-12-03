local http = require("neocloud:http")

pcall(function()
	require("kv://apps/registry"):put("telemetry", {
		title = "Telemetry", url = "/apps/telemetry/", icon = "chart_bar_alt_fill", color = "#5553ab",
		description = "Read application logs on this NeoCloud node.",
	})
end)

http.on_request(function(req)
	if req.method == "GET" and req.path == "/api/health" then
		return { status = "ok", logs = "operator-api", traces = "unavailable" }
	end
	return http.response(404, { error = "Not found" })
end)
