
#include <SdkExport.h>
#include <iostream>
#include <thread>
#include <cassert>
#include <chrono>
#include <cmath>

struct TimeGuard {

public:
	enum class ETimeUnitType : uint8_t {
		// 毫秒
		Ms,
		// 秒
		S
	};
public:
	TimeGuard(const std::string& prefix, ETimeUnitType type = ETimeUnitType::S)
		:tut_(type)
		, show_pre_fix_(prefix) {

		start_ = std::chrono::steady_clock::now();
	}
	~TimeGuard() {
		using namespace std::literals;
		const auto end = std::chrono::steady_clock::now();
		std::cout << "["
			<< show_pre_fix_
			<< "]"
			<< "\ttaks "
			<< (end - start_) / (tut_ == ETimeUnitType::S ? 1s : 1ms)
			<< (tut_ == ETimeUnitType::S ? "s" : "ms")
			<< std::endl;
	}
private:
	std::chrono::time_point<std::chrono::steady_clock> start_;
	std::string show_pre_fix_;
	ETimeUnitType tut_{ ETimeUnitType::S };
};



int main(int argc, char* argv[]) {

	using namespace titic;


	std::string sensorIpAddress{ "127.0.0.1" };
	if (argc >= 2) {
		sensorIpAddress = argv[1];
	}
	std::cout << "sensor ip address:\t" << sensorIpAddress << std::endl;
	SdkSoftControlAndDataReciveClient client{ sensorIpAddress.c_str(),
		SdkDataClient::DataClientOptions::EPointCloudConfigOpt::UINT8_TO_REAL_DATA };

	client.init_client();


	{
		TimeGuard tg("wait_cients_connect_to_server");
		auto waitResult = client.wait_cients_connect_to_server(5);
		std::cout << "connect state:\t" << waitResult.first << "\t connect state value:\t" << waitResult.second << std::endl;
	}


	auto ShowRecData = [&client]()->bool {

		TimeGuard tg("try_get_point_cloud", TimeGuard::ETimeUnitType::Ms);
		// 一直等待，直到接收到点云数据
		constexpr std::int64_t waitTime{ -1 };
		auto result = client.try_get_point_cloud(waitTime);
		if (result.first) {

		   for (const auto& ref : result.second) {

			   // 帧ID
			   std::cout << ref->frame_id_ << std::endl;
			   // 行数
			   std::cout << ref->rows_ << std::endl;
			   // 列数
			   std::cout << ref->cols_ << std::endl;


			   for (size_t index = 0; index < ref->uniform_vertex_real_.size(); ++index) {

				   size_t rowIndex = std::floor(index / ref->cols_);
				   size_t colIndex = index % ref->cols_;
				 
				   // 列索引
				   double z = ref->uniform_vertex_real_[index];
				   double x = ref->sample_begin_x_ + colIndex * ref->resolution_x_;
				   double y = ref->sample_begin_y_ + rowIndex * ref->resolution_y_;
				   std::cout << "row index:\t" << rowIndex << "\t col index:\t" << colIndex << "\t x:\t" << x << "\t y:\t" << y << "\t z:\t" << z << std::endl;
			   }
		   }
		}
		return result.first;
	};

	std::uint64_t loopCount{ 0 };
	while (loopCount < 2) {
		++loopCount;
		ShowRecData();
	}

	client.unit_client();

}

