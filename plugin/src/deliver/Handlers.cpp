// The one list of item handlers. A new handler kind = a new Handler subclass + one line here.

#include "deliver/AddFormHandler.h"
#include "deliver/Registry.h"

namespace deliver
{
	std::vector<std::unique_ptr<Handler>> CreateHandlers()
	{
		std::vector<std::unique_ptr<Handler>> list;
		list.push_back(std::make_unique<AddFormHandler>());
		return list;
	}
}
