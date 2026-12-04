from edcon_foundry.www.foundry.index import login_required

no_cache = 1


def get_context(context):
	login_required("/foundry/reports")
	context.no_cache = 1
	context.title = "Dashboard – EDCons Foundry"
	return context
