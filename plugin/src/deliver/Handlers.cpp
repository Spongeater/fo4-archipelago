// The one list of item handlers. A new handler kind = a new Handler subclass + one line here.

#include "deliver/AddFormHandler.h"
#include "deliver/CollectibleHandler.h"
#include "deliver/ForceWeatherHandler.h"
#include "deliver/ProgressivePerkHandler.h"
#include "deliver/RecruitCompanionHandler.h"
#include "deliver/Registry.h"
#include "deliver/SpawnActorHandler.h"
#include "deliver/SpawnUniqueHandler.h"
#include "deliver/StoryItemHandler.h"
#include "deliver/SetGlobalHandler.h"
#include "deliver/SpawnTokenHandler.h"
#include "deliver/TokenItemHandler.h"

namespace deliver
{
	std::vector<std::unique_ptr<Handler>> CreateHandlers()
	{
		std::vector<std::unique_ptr<Handler>> list;
		list.push_back(std::make_unique<AddFormHandler>());
		list.push_back(std::make_unique<SpawnActorHandler>());
		list.push_back(std::make_unique<ForceWeatherHandler>());
		list.push_back(std::make_unique<CollectibleHandler>());
		list.push_back(std::make_unique<StoryItemHandler>());
		list.push_back(std::make_unique<TokenItemHandler>());
		list.push_back(std::make_unique<SpawnTokenHandler>());
		list.push_back(std::make_unique<SetGlobalHandler>());
		list.push_back(std::make_unique<ProgressivePerkHandler>());
		list.push_back(std::make_unique<RecruitCompanionHandler>());
		list.push_back(std::make_unique<SpawnUniqueHandler>());
		return list;
	}
}
