local http = require("neocloud:http")

http.on_request(function(request)
	if request.method == "GET" and (request.path == "/" or request.path == "/api/health") then
		return { status = "ok" }
	end
	return http.response(404, { error = "Not found" })
end)
