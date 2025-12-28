// MIT License
//
// Copyright (c) 2022 titic
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
//
// Author(s): titic

#include <SdkExport.h>
#include <iostream>
#include <thread>
#include <atomic>


class FrameCallbackPrint final : public titic::IFrameCallbackInterface {

public:
    /// \copydoc titic::IFrameCallbackInterface::frame_trigger  
    virtual void frame_trigger(titic::SFrameProfilePtr frame_ptr) override;

    /// \copydoc titic::IFrameCallbackInterface::frame_trigger  
    virtual void frame_trigger(titic::SFramePointCloudPtr frame_ptr) override;

    /// \copydoc  titic::IFrameCallbackInterface::frame_trigger   
    virtual void frame_trigger(titic::SFrameImagePtr frame_ptr) override;

	/// \copydoc  titic::IFrameCallbackInterface::frame_trigger   
	virtual void frame_trigger(titic::SToolsBlockDataListPtr frame_ptr) override;

	uint64_t GetAllCount() {
		return 	 rec_count_;
	}

private:
    std::atomic<uint64_t> rec_count_{ 0 };
};


int main(int argc, char* argv[]) {
    using namespace titic;

	std::shared_ptr<FrameCallbackPrint> cbInstance = std::make_shared<FrameCallbackPrint>();

    SdkDataClient::DataClientOptions opts;
    opts.server_address_ = "127.0.0.1";
    opts.server_port_ = 10062;
	opts.point_cloud_opt_ = SdkDataClient::DataClientOptions::EPointCloudConfigOpt::UINT8_TO_REAL_DATA;	
    opts.frame_cb_ = cbInstance;
    if (argc >= 2) {        
        opts.server_address_ = argv[1];          
    }
    if (argc >= 3) {
        opts.server_port_ = static_cast<unsigned short>(std::atoi(argv[2]));
    }

    std::cout << "server ip address:\t" << opts.server_address_ << ":\t port:\t" << opts.server_port_ << std::endl;
    SdkDataClient client(opts);
    client.init_client();
    client.run_client();
    while (true){
        std::this_thread::sleep_for(std::chrono::seconds(2));
		std::cout << "rec count:\t" << cbInstance->GetAllCount() << std::endl;
    }
    client.unit_client();
    return 0;
}



void FrameCallbackPrint::frame_trigger(titic::SFrameProfilePtr frame_ptr) {
	std::cout << "Profile:\t" << rec_count_++
		<< "\t\tframe id:\t" << frame_ptr->frame_id_ << std::endl;
}

void FrameCallbackPrint::frame_trigger(titic::SFramePointCloudPtr frame_ptr) {


	std::cout << "PointCloud:\t" << rec_count_++ << std::endl
			  << "\t\tframe id:\t" << frame_ptr->frame_id_ << std::endl
			  << "\t\t\t group guid:\t" << std::get<0>(frame_ptr->group_info_)
			  << "\t seq type:\t" << static_cast<int>(std::get<1>(frame_ptr->group_info_))
			  << "\t seq index:\t" << std::get<2>(frame_ptr->group_info_) << std::endl;

}


void FrameCallbackPrint::frame_trigger(titic::SFrameImagePtr frame_ptr) {

    std::cout << "Image:\t" << rec_count_++ << "\timage_width:\t" << frame_ptr->image_width_ <<
		"\timage_height:\t" << frame_ptr->image_height_ << std::endl;
}


void FrameCallbackPrint::frame_trigger(titic::SToolsBlockDataListPtr frame_ptr) {

	std::cout << "BlockData frame index:\t" << frame_ptr->frame_id_ << std::endl;

	for (const auto& ref : frame_ptr->data_) {
		std::cout << "------tool index:\t" << ref.first << std::endl;
		std::cout << "------blockdata item count:\t" << ref.second.size() << std::endl;
		for (const auto& inRef : ref.second) {
			std::cout << "---------------name:\t" << inRef->name_ << std::endl;
			std::cout << "---------------type:\t" << static_cast<int>(inRef->type_) << std::endl;
			if (inRef->type_ == titic::BlockData::Type::Point3DSet) {				
				titic::Point3DBlockData * truePtr = dynamic_cast<titic::Point3DBlockData*>(inRef.get());
				std::cout << "------------------point count:\t" << truePtr->points_.size() << std::endl;
				// 如果点个数大于0，打印第一个点坐标信息
				if (truePtr->points_.size() > 0) {

					const auto& valueRef = truePtr->points_.front();
					std::cout << "-------------------------------x:\t" << std::get<0>(valueRef)
						<< "\ty:\t" << std::get<1>(valueRef)
						<< "\tz:\t" << std::get<2>(valueRef)
						<< std::endl;
																				   
				}
			}
		}
	}

}


