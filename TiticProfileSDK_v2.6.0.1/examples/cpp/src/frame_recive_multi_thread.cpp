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
#include <array>


class FrameCallbackPrint final : public titic::IFrameCallbackInterface {

public:
	FrameCallbackPrint(const std::string& name)
		:name_(name) {}
	

public:
    /// \copydoc titic::IFrameCallbackInterface::frame_trigger  
    virtual void frame_trigger(titic::SFrameProfilePtr frame_ptr) override;

    /// \copydoc titic::IFrameCallbackInterface::frame_trigger  
    virtual void frame_trigger(titic::SFramePointCloudPtr frame_ptr) override;

    /// \copydoc  titic::IFrameCallbackInterface::frame_trigger   
    virtual void frame_trigger(titic::SFrameImagePtr frame_ptr) override;

	/// \copydoc  titic::IFrameCallbackInterface::frame_trigger   
	virtual void frame_trigger(titic::SToolsBlockDataListPtr frame_ptr) override;
private:
    std::atomic<uint64_t> rec_count_{ 0 };
	std::string name_;
};


int main(int argc, char* argv[]) {
    using namespace titic;

	constexpr size_t clientCount{ 2 };
	if (argc < 3) {
		std::cout << "need two sensor ip!" << std::endl;
		return -1;
	}



	std::array<std::shared_ptr<SdkDataClient>, clientCount> clients;

	
	for (size_t index = 0; index < clientCount; ++index) {

		SdkDataClient::DataClientOptions opts;
		opts.server_port_ = 10062;
		opts.server_address_ = argv[index + 1];
		opts.point_cloud_opt_ = SdkDataClient::DataClientOptions::EPointCloudConfigOpt::UINT8_TO_REAL_DATA;
		const std::string clientName = "client-" + std::to_string(index);
		opts.frame_cb_ = std::make_shared<FrameCallbackPrint>(clientName);

		std::cout << "sensor ip address:\t" << opts.server_address_ << ":\t port:\t" << opts.server_port_ << std::endl;
		clients[index] = std::make_shared< SdkDataClient>(opts);
		clients[index]->init_client();
		clients[index]->run_client();

	}
   
	uint64_t tryCount{ 0 };
    while (++tryCount < 1000){
        std::this_thread::sleep_for(std::chrono::seconds(1));
    }

	for (size_t index = 0; index < clientCount; ++index) {
		clients[index]->unit_client();
	}    
    return 0;
}



void FrameCallbackPrint::frame_trigger(titic::SFrameProfilePtr frame_ptr) {
	
	std::cout
		<< name_ << std::endl
		<<"Profile:\t" << rec_count_++ << "\t" << frame_ptr->frame_id_ << std::endl;
}

void FrameCallbackPrint::frame_trigger(titic::SFramePointCloudPtr frame_ptr) {

	std::cout 
		<< name_ << std::endl
		<< "PointCloud:\t" << rec_count_++ << std::endl
		<< "\t\tframe id:\t" << frame_ptr->frame_id_ << std::endl
		<< "\t\t\t group guid:\t" << std::get<0>(frame_ptr->group_info_)
		<< "\t seq type:\t" << static_cast<int>(std::get<1>(frame_ptr->group_info_))
		<< "\t seq index:\t" << std::get<2>(frame_ptr->group_info_) << std::endl;

}


void FrameCallbackPrint::frame_trigger(titic::SFrameImagePtr frame_ptr) {
    std::cout 
		<< name_ << std::endl
		<< "Image:\t" << rec_count_++ << "\t" << frame_ptr->image_width_ << std::endl;
}


void FrameCallbackPrint::frame_trigger(titic::SToolsBlockDataListPtr frame_ptr) {
	std::cout
		<< name_ << std::endl
		<< "BlockData frame index:\t" << frame_ptr->frame_id_ << std::endl;


}


