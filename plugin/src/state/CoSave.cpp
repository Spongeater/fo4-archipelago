#include "state/CoSave.h"

#include "state/CheckQueue.h"
#include "state/DeliveredCopies.h"
#include "state/SlotItems.h"
#include "state/Unlocks.h"
#include "state/Counters.h"
#include "state/ReceivedIndex.h"
#include "state/SlotBinding.h"
#include "state/StripSet.h"

namespace state::CoSave
{
	namespace
	{
		constexpr auto kUniqueID = FourCC("FOAP");

		std::function<void()> g_revertHandler;  // set once at startup, before any game is loaded

		void OnRevert(const F4SE::SerializationInterface*)
		{
			REX::INFO("Co-save: revert (game state cleared)");
			Unlock();
			CheckQueue::Revert();
			SlotBinding::Revert();
			ReceivedIndex::Revert();
			Counters::Revert();
			StripSet::Revert();
			DeliveredCopies::Revert();
			SlotItems::Revert();
			Unlocks::Revert();
			if (g_revertHandler) {
				g_revertHandler();
			}
		}

		struct RawRecord
		{
			std::uint32_t          type;
			std::uint32_t          version;
			std::vector<std::byte> data;
		};

		std::mutex             g_lockMutex;  // the locked state: save/load callbacks and the status reader
		std::vector<RawRecord> g_kept;       // a locked save's records, written back unchanged
		std::string            g_lockReason;

		void WriteHead(const F4SE::SerializationInterface* a_intfc)
		{
			if (a_intfc->OpenRecord(SaveFormat::kHead.type, SaveFormat::kHead.version)) {
				a_intfc->WriteRecordData(SaveFormat::kFormat);
				WriteString(a_intfc, F4SE::GetPluginVersion().string());
			}
		}

		void OnSave(const F4SE::SerializationInterface* a_intfc)
		{
			{
				std::scoped_lock lock(g_lockMutex);
				if (!g_lockReason.empty()) {
					for (const auto& r : g_kept) {
						a_intfc->WriteRecord(r.type, r.version, r.data.data(), static_cast<std::uint32_t>(r.data.size()));
					}
					REX::WARN("Co-save: this save is from a newer FO4 Archipelago; its {} record(s) were written back unchanged", g_kept.size());
					return;
				}
			}
			WriteHead(a_intfc);  // first, so a newer or older DLL can check the format before anything else
			CheckQueue::Save(a_intfc);
			SlotBinding::Save(a_intfc);
			ReceivedIndex::Save(a_intfc);
			Counters::Save(a_intfc);
			StripSet::Save(a_intfc);
			DeliveredCopies::Save(a_intfc);
			SlotItems::Save(a_intfc);
			Unlocks::Save(a_intfc);
		}

		// Hand one record to its owner. Returns false if no owner claims it (cannot happen once Refusals passed).
		bool Dispatch(const RawRecord& a_record)
		{
			const Reader  reader{ a_record.data };
			const auto*   r = &reader;
			const auto    t = a_record.type;
			const auto    v = a_record.version;
			const auto    n = static_cast<std::uint32_t>(a_record.data.size());
			return CheckQueue::Load(r, t, v, n) || SlotBinding::Load(r, t, v, n) || ReceivedIndex::Load(r, t, v, n) ||
			       Counters::Load(r, t, v, n) || StripSet::Load(r, t, v, n) || DeliveredCopies::Load(r, t, v, n) ||
			       SlotItems::Load(r, t, v, n) || Unlocks::Load(r, t, v, n);
		}

		void OnLoad(const F4SE::SerializationInterface* a_intfc)
		{
			// Start clean: a save without our records (older build, or no mod) means no state.
			CheckQueue::Revert();
			SlotBinding::Revert();
			ReceivedIndex::Revert();
			Counters::Revert();
			StripSet::Revert();
			DeliveredCopies::Revert();
			SlotItems::Revert();
			Unlocks::Revert();

			// Read everything first: the decision to refuse needs every record, and F4SE cannot rewind.
			std::vector<RawRecord>             records;
			std::vector<SaveFormat::Seen>      seen;
			std::optional<std::uint32_t>       format;
			std::string                        writer;
			std::uint32_t type = 0, version = 0, length = 0;
			while (a_intfc->GetNextRecordInfo(type, version, length)) {
				RawRecord r{ type, version, std::vector<std::byte>(length) };
				if (length > 0 && a_intfc->ReadRecordData(r.data.data(), length) != length) {
					REX::ERROR("Co-save: record {} is shorter than its header says; ignored", SaveFormat::FourCCName(type));
					continue;
				}
				if (type == SaveFormat::kHead.type) {
					const Reader  head{ r.data };
					std::uint32_t left = length, value = 0;
					if (head.ReadRecordDataEx(left, value) == sizeof(value)) {
						format = value;
						SaveFormat::ReadString(&head, left, writer);  // optional; only for the log
					}
				}
				seen.push_back({ type, version });
				records.push_back(std::move(r));
			}
			if (format) {
				REX::INFO("Co-save: format {} written by FO4 Archipelago {}", *format, writer.empty() ? "?" : writer);
			} else if (!records.empty()) {
				REX::INFO("Co-save: no HEAD record (saved before 8c); reading as format 1");
			}

			if (auto refusals = SaveFormat::Refusals(format, seen); !refusals.empty()) {
				for (const auto& why : refusals) {
					REX::ERROR("Co-save: {}", why);
				}
				REX::ERROR("Co-save: this save was made by a newer FO4 Archipelago. Its Archipelago state is kept "
						   "unchanged, but nothing is sent or received until you update the mod.");
				std::scoped_lock lock(g_lockMutex);
				g_kept = std::move(records);
				g_lockReason = refusals.front();
				return;
			}

			for (const auto& r : records) {
				if (r.type == SaveFormat::kHead.type) {
					continue;
				}
				const auto* known = std::ranges::find(SaveFormat::kRecords, r.type, &SaveFormat::Record::type);
				if (known != std::end(SaveFormat::kRecords) && r.version < known->version) {
					REX::INFO("Co-save: {} ({}) is v{}; reading it as an older version, the next save writes v{}",
						SaveFormat::FourCCName(r.type), known->what, r.version, known->version);
				}
				if (!Dispatch(r)) {
					REX::WARN("Co-save: no owner for record {} v{}", SaveFormat::FourCCName(r.type), r.version);
				}
			}
		}
	}

	bool Locked()
	{
		std::scoped_lock lock(g_lockMutex);
		return !g_lockReason.empty();
	}

	std::string LockReason()
	{
		std::scoped_lock lock(g_lockMutex);
		return g_lockReason;
	}

	void Unlock()
	{
		std::scoped_lock lock(g_lockMutex);
		g_kept.clear();
		g_lockReason.clear();
	}

	bool Register()
	{
		const auto* intfc = F4SE::GetSerializationInterface();
		if (!intfc) {
			REX::CRITICAL("Co-save: serialization interface unavailable");
			return false;
		}
		intfc->SetUniqueID(kUniqueID);
		intfc->SetRevertCallback(OnRevert);
		intfc->SetSaveCallback(OnSave);
		intfc->SetLoadCallback(OnLoad);
		return true;
	}

	void SetRevertHandler(std::function<void()> a_handler)
	{
		g_revertHandler = std::move(a_handler);
	}

	bool WriteString(const F4SE::SerializationInterface* a_intfc, std::string_view a_str)
	{
		const auto len = static_cast<std::uint16_t>(std::min<std::size_t>(a_str.size(), 0xFFFF));
		return a_intfc->WriteRecordData(len) && (len == 0 || a_intfc->WriteRecordData(a_str.data(), len));
	}
}
